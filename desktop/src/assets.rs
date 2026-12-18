use crate::{
    Result,
    workspace::{Workspace, checked_file, clean, safe},
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::HashSet,
    fs,
    io::{Read, Seek},
    path::Path,
    process::{Command, Stdio},
    time::{Duration, Instant},
};
const BAD: &str = "Medya envanteri, bağlantılar veya dosya sınırı geçersiz.";
fn probe(exe: &Path, file: fs::File) -> Result<Value> {
    use std::os::windows::process::CommandExt;
    if !exe.is_absolute()
        || !exe.is_file()
        || !exe
            .file_name()
            .is_some_and(|s| s.eq_ignore_ascii_case("ffprobe.exe"))
    {
        return Err("ffprobe.exe için tam yol belirt.");
    }
    let mut child = Command::new(exe)
        .creation_flags(0x08000000)
        .args([
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-show_entries",
            "format=duration,format_name:stream=codec_name,codec_type,width,height",
            "-of",
            "json",
            "pipe:0",
        ])
        .stdin(file)
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| BAD)?;
    let mut stdout = child.stdout.take().ok_or(BAD)?;
    let read = std::thread::spawn(move || {
        let mut out = Vec::new();
        Read::by_ref(&mut stdout)
            .take(1048577)
            .read_to_end(&mut out)
            .map(|_| out)
    });
    let start = Instant::now();
    loop {
        if let Some(status) = child.try_wait().map_err(|_| BAD)? {
            if !status.success() {
                return Err(BAD);
            }
            break;
        }
        if start.elapsed() > Duration::from_secs(30) {
            let _ = child.kill();
            let _ = child.wait();
            return Err(BAD);
        }
        std::thread::sleep(Duration::from_millis(40))
    }
    let raw = read.join().map_err(|_| BAD)?.map_err(|_| BAD)?;
    if raw.len() > 1048576 {
        return Err(BAD);
    }
    let v: Value = serde_json::from_slice(&raw).map_err(|_| BAD)?;
    if !v["streams"].as_array().is_some_and(|rows| !rows.is_empty()) {
        return Err(BAD);
    }
    Ok(v)
}
pub fn verify(ws: &Workspace, strict: bool, ffprobe: Option<&Path>) -> Result<Value> {
    let manifest: Value =
        serde_json::from_str(&ws.read("assets/manifest.json")?).map_err(|_| BAD)?;
    let rows = manifest.as_array().ok_or(BAD)?;
    if rows.len() > 10000 {
        return Err(BAD);
    }
    let dir = ws.0.join("assets").join("files");
    if dir.try_exists().map_err(|_| BAD)?
        && (!safe(&dir) || dir.canonicalize().map_err(|_| BAD)? != dir)
    {
        return Err(BAD);
    }
    let (mut names, mut ids) = (HashSet::new(), HashSet::new());
    let mut verified = 0u64;
    let mut results = vec![];
    let mut ok = true;
    for row in rows {
        let id = row["id"].as_str().ok_or(BAD)?;
        let name = row["filename"].as_str().ok_or(BAD)?;
        let expected = row["sha256"].as_str().ok_or(BAD)?;
        if id.trim().is_empty()
            || !ids.insert(id)
            || !clean(&name.to_lowercase())
            || name.contains(['/', '\\'])
            || !names.insert(name.to_lowercase())
            || expected.len() != 64
            || !expected.bytes().all(|b| b.is_ascii_hexdigit())
        {
            return Err(BAD);
        }
        let path = dir.join(name);
        if !path.try_exists().map_err(|_| BAD)? {
            ok = false;
            results.push(json!({"id":id,"status":"missing"}));
            continue;
        }
        let (mut file, len) = checked_file(&path, false, u64::MAX)?;
        let stamp = file
            .metadata()
            .and_then(|m| m.modified())
            .map_err(|_| BAD)?;
        let mut sha = Sha256::new();
        let n =
            std::io::copy(&mut Read::by_ref(&mut file).take(len + 1), &mut sha).map_err(|_| BAD)?;
        if n != len
            || file
                .metadata()
                .and_then(|m| m.modified())
                .map_err(|_| BAD)?
                != stamp
        {
            return Err(BAD);
        }
        let hash = format!("{:x}", sha.finalize());
        let mut item = json!({"id":id,"sha256":hash,"bytes":len,"status":"mismatch"});
        if hash == expected {
            verified = verified.checked_add(len).ok_or(BAD)?;
            item["status"] = json!("ok");
            if let Some(exe) = ffprobe {
                file.rewind().map_err(|_| BAD)?;
                item["media"] = probe(exe, file)?
            }
        } else {
            ok = false
        }
        results.push(item)
    }
    let mut extra = vec![];
    if strict && dir.exists() {
        for (i, item) in fs::read_dir(&dir).map_err(|_| BAD)?.enumerate() {
            if i >= 10000 {
                return Err(BAD);
            }
            let name = item
                .map_err(|_| BAD)?
                .file_name()
                .to_string_lossy()
                .into_owned();
            if !names.contains(&name.to_lowercase()) {
                extra.push(name)
            }
        }
    }
    Ok(
        json!({"ok":ok&&extra.is_empty(),"assets":results,"verified_bytes":verified,"unregistered":extra}),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    fn fixture() -> (tempfile::TempDir, Workspace, Value) {
        let d = tempfile::tempdir().unwrap();
        fs::create_dir_all(d.path().join("assets/files")).unwrap();
        fs::write(d.path().join("assets/files/clip.mp4"), b"media").unwrap();
        let ws = Workspace::new(d.path()).unwrap();
        let row = json!({"id":"one","filename":"clip.mp4","sha256":crate::digest(b"media")});
        set(&ws, json!([row]));
        (d, ws, row)
    }
    fn set(ws: &Workspace, v: Value) {
        fs::write(ws.0.join("assets/manifest.json"), v.to_string()).unwrap()
    }
    #[test]
    fn complete_inventory_and_unlisted_items() {
        let (_d, ws, _) = fixture();
        let v = verify(&ws, true, None).unwrap();
        assert_eq!(v["verified_bytes"], 5);
        assert_eq!(v["ok"], true);
        fs::create_dir(ws.0.join("assets/files/extra")).unwrap();
        assert_eq!(verify(&ws, true, None).unwrap()["ok"], false)
    }
    #[test]
    fn duplicate_filename() {
        let (_d, ws, row) = fixture();
        let mut other = row.clone();
        other["id"] = json!("two");
        set(&ws, json!([row, other]));
        assert!(verify(&ws, true, None).is_err())
    }
    #[test]
    fn empty_inventory_requires_explicit_strict_check() {
        let (_d, ws, _) = fixture();
        set(&ws, json!([]));
        assert_eq!(verify(&ws, false, None).unwrap()["ok"], true);
        assert_eq!(verify(&ws, true, None).unwrap()["ok"], false)
    }
    #[test]
    fn mismatch_not_probed_or_counted() {
        let (_d, ws, _) = fixture();
        fs::write(ws.0.join("assets/files/clip.mp4"), "changed").unwrap();
        let v = verify(&ws, true, Some(Path::new("absent"))).unwrap();
        assert_eq!(v["verified_bytes"], 0);
        assert_eq!(v["assets"][0]["status"], "mismatch")
    }
}
