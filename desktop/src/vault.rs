//! User-owned Markdown records. Titles never become paths. Completing a task
//! adds a separate receipt tied to the exact file the user reviewed.
use crate::{Result, checkpoint::save_new, digest, search::fold, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    fs,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};
const BAD: &str = "Başlığı, kayıt türünü ve metin uzunluğunu kontrol et.";
const STALE: &str = "Görev değişti. Listeyi yenileyip tekrar incele.";
fn field<'a>(v: &'a Value, k: &str, n: usize) -> Result<&'a str> {
    let s = match v.get(k) {
        None => "",
        Some(x) => x.as_str().ok_or(BAD)?.trim(),
    };
    if s.chars().count() > n || s.contains('\0') {
        return Err(BAD);
    }
    Ok(s)
}
fn category(name: &str) -> Option<&str> {
    let rest = name.strip_prefix("EH-")?.strip_suffix(".md")?;
    let (ts, tail) = rest.split_once('-')?;
    let (kind, hash) = tail.split_once('-')?;
    if ts.len() != 20
        || !ts.bytes().all(|b| b.is_ascii_digit())
        || hash.len() != 12
        || !hash.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return None;
    }
    match kind {
        "note" | "decision" | "task" | "session" | "inbox" => Some(kind),
        _ => None,
    }
}
fn markdown(v: &Value) -> Result<String> {
    let title = field(v, "title", 140)?;
    let body = field(v, "body", 16000)?;
    let source = field(v, "source", 1000)?;
    let next = field(v, "next", 500)?;
    if title.is_empty()
        || body.is_empty()
        || [title, source, next]
            .iter()
            .any(|s| s.contains(['\r', '\n']))
    {
        return Err(BAD);
    }
    let kind = field(v, "kind", 16)?;
    let label = match kind {
        "note" => "Not",
        "decision" => "Karar",
        "task" => "Görev",
        "session" => "Oturum",
        "inbox" => "Gelen kutusu",
        _ => return Err(BAD),
    };
    let mut md = format!("# {title}\n\n**{label}**\n\n{body}\n");
    if !source.is_empty() {
        md.push_str(&format!("\n## Kaynak\n\n{source}\n"))
    }
    if !next.is_empty() {
        md.push_str(&format!("\n## Sonraki adım\n\n{next}\n"))
    }
    Ok(md)
}
pub fn capture(root: &Path, v: &Value) -> Result<String> {
    let md = markdown(v)?;
    let time = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| BAD)?
        .as_nanos();
    let name = format!(
        "EH-{time:020}-{}-{}.md",
        field(v, "kind", 16)?,
        &digest(md.as_bytes())[..12]
    );
    fs::create_dir_all(root).map_err(|_| "Kasa oluşturulamadı.")?;
    let ws = Workspace::new(root)?;
    save_new(&ws.0.join(&name), md.as_bytes())?;
    Ok(name)
}
/// Exact normalized title matches are a review aid, not proof of contradiction.
pub fn related_decisions(root: &Path, title: &str) -> Result<Vec<Value>> {
    let title = title.trim();
    if title.is_empty() || title.chars().count() > 140 {
        return Err(BAD);
    }
    let mut offset = 0;
    let mut matches = Vec::new();
    loop {
        let page = page(root, title, "decision", offset)?;
        let rows = page["rows"].as_array().ok_or(BAD)?;
        for row in rows {
            if row["title"]
                .as_str()
                .is_some_and(|s| fold(s.trim()) == fold(title))
            {
                matches.push(row.clone());
                if matches.len() == 10 {
                    return Ok(matches);
                }
            }
        }
        offset += rows.len();
        if rows.is_empty() || offset >= page["matched"].as_u64().unwrap_or(0) as usize {
            return Ok(matches);
        }
    }
}
fn receipt(name: &str, hash: &str) -> String {
    format!("Done-{}-{hash}.md", name.trim_end_matches(".md"))
}
pub fn complete(root: &Path, name: &str, hash: &str) -> Result<()> {
    if category(name) != Some("task") {
        return Err(STALE);
    }
    let ws = Workspace::new(root)?;
    if digest(ws.read(name)?.as_bytes()) != hash {
        return Err(STALE);
    }
    let body = format!(
        "# Tamamlandı\n\n[[{}]]\n\nSHA-256: {hash}\n",
        name.trim_end_matches(".md")
    );
    save_new(&ws.0.join(receipt(name, hash)), body.as_bytes())
}
pub fn browse(root: &Path, query: &str, filter: &str) -> Result<Value> {
    page(root, query, filter, 0)
}
pub fn page(root: &Path, query: &str, filter: &str, offset: usize) -> Result<Value> {
    if query.chars().count() > 256 {
        return Err(BAD);
    }
    let mut rows = vec![];
    let mut tasks = 0;
    let mut count = 0;
    let mut matched = 0;
    let mut skipped = 0;
    if root.try_exists().map_err(|_| BAD)? {
        let ws = Workspace::new(root)?;
        let mut names = vec![];
        for (i, e) in fs::read_dir(&ws.0)
            .map_err(|_| "Kasa okunamadı.")?
            .enumerate()
        {
            if i >= 10000 {
                return Err("Kasa tarama sınırı aşıldı.");
            }
            let name = e
                .map_err(|_| BAD)?
                .file_name()
                .to_string_lossy()
                .into_owned();
            if category(&name).is_some() {
                names.push(name)
            }
        }
        names.sort_unstable();
        let needle = fold(query.trim());
        let mut bytes = 0;
        for name in names.into_iter().rev() {
            let kind = category(&name).ok_or(BAD)?;
            let Ok(body) = ws.read(&name) else {
                skipped += 1;
                continue;
            };
            bytes += body.len();
            if bytes > 64 * 1024 * 1024 {
                return Err("Kasa 64 MiB tarama sınırını aşıyor.");
            }
            let hash = digest(body.as_bytes());
            let done = kind == "task"
                && ws
                    .read(&receipt(&name, &hash))
                    .is_ok_and(|s| s.contains(&format!("SHA-256: {hash}")));
            if kind == "task" && !done {
                tasks += 1
            }
            count += 1;
            if !(filter == "all"
                || filter == kind
                || (filter == "open" && kind == "task" && !done)
                || (filter == "done" && done))
            {
                continue;
            }
            if !needle.is_empty() && !fold(&body).contains(&needle) {
                continue;
            }
            matched += 1;
            if matched > offset && rows.len() < 50 {
                let title = body
                    .lines()
                    .next()
                    .unwrap_or("")
                    .trim_start_matches("# ")
                    .chars()
                    .take(140)
                    .collect::<String>();
                rows.push(json!({"title":title,"kind":kind,"path":name,"hash":hash,"done":done,"body":body.chars().take(18000).collect::<String>()}))
            }
        }
    }
    Ok(
        json!({"root":root.to_string_lossy(),"rows":rows,"count":count,"tasks":tasks,"matched":matched,"skipped":skipped,"offset":offset}),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn decision_review_is_scoped_to_normalized_title_and_kind() {
        let d = tempfile::tempdir().unwrap();
        let mut v = json!({"title":"Cache", "body":"First", "kind":"decision"});
        capture(d.path(), &v).unwrap();
        v["kind"] = json!("note");
        capture(d.path(), &v).unwrap();
        assert_eq!(related_decisions(d.path(), "cache").unwrap().len(), 1);
        assert!(related_decisions(d.path(), "other").unwrap().is_empty());
    }
    fn sample() -> Value {
        json!({"title":"İş planı","body":"Önce doğrula","kind":"task","next":"Test et","source":"docs/PLAN.md"})
    }
    #[test]
    fn reopen() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path().join("vault");
        let n = capture(&p, &sample()).unwrap();
        let v = browse(&p, "iş", "open").unwrap();
        assert_eq!(v["tasks"], 1);
        assert_eq!(v["rows"][0]["path"], n);
        assert!(
            v["rows"][0]["body"]
                .as_str()
                .unwrap()
                .contains("docs/PLAN.md")
        )
    }
    #[test]
    fn external_edit() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path();
        let n = capture(p, &sample()).unwrap();
        let v = browse(p, "", "all").unwrap();
        let hash = v["rows"][0]["hash"].as_str().unwrap();
        fs::write(p.join(&n), "edited").unwrap();
        assert!(complete(p, &n, hash).is_err());
        assert_eq!(browse(p, "", "open").unwrap()["tasks"], 1)
    }
    #[test]
    fn receipt_survives_restart() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path();
        let n = capture(p, &sample()).unwrap();
        let raw = fs::read(p.join(&n)).unwrap();
        complete(p, &n, &digest(&raw)).unwrap();
        assert_eq!(browse(p, "", "done").unwrap()["matched"], 1);
        assert_eq!(fs::read(p.join(&n)).unwrap(), raw);
        fs::write(p.join(&n), "new").unwrap();
        assert_eq!(browse(p, "", "open").unwrap()["matched"], 1)
    }
    #[test]
    fn never_use_title_as_path() {
        let d = tempfile::tempdir().unwrap();
        let mut v = sample();
        v["title"] = json!("../private");
        let name = capture(d.path(), &v).unwrap();
        assert!(!name.contains('/'));
        assert!(complete(d.path(), "../a.md", "").is_err())
    }
    #[test]
    fn unrelated_notes_not_loaded() {
        let d = tempfile::tempdir().unwrap();
        fs::write(d.path().join("other.md"), "private").unwrap();
        assert_eq!(browse(d.path(), "", "all").unwrap()["count"], 0)
    }
    #[test]
    fn invalid_input_does_not_initialize() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path().join("unused");
        assert!(capture(&p, &json!({})).is_err());
        assert!(!p.exists())
    }
}

const DAMAGED: &str = "Kasa yedeği doğrulanamadı.";
const MAX_BACKUP: usize = 96 * 1024 * 1024;
fn record_name(name: &str) -> bool {
    if category(name).is_some() {
        return true;
    }
    let Some((base, hash)) = name
        .strip_prefix("Done-")
        .and_then(|s| s.strip_suffix(".md"))
        .and_then(|s| s.rsplit_once('-'))
    else {
        return false;
    };
    category(&format!("{base}.md")) == Some("task")
        && hash.len() == 64
        && hash.bytes().all(|b| b.is_ascii_hexdigit())
}
pub fn backup(root: &Path, dest: &Path) -> Result<usize> {
    let ws = Workspace::new(root)?;
    if dest.extension().and_then(|s| s.to_str()) != Some("json") {
        return Err("JSON dosyası seç.");
    }
    let out = std::path::absolute(dest).map_err(|_| DAMAGED)?;
    if out
        .parent()
        .ok_or(DAMAGED)?
        .canonicalize()
        .map_err(|_| DAMAGED)?
        .starts_with(&ws.0)
    {
        return Err("Yedeği kasa dışında sakla.");
    }
    let mut files = vec![];
    let mut bytes = 0;
    for (index, entry) in fs::read_dir(&ws.0).map_err(|_| DAMAGED)?.enumerate() {
        if index >= 10000 {
            return Err(DAMAGED);
        }
        let name = entry
            .map_err(|_| DAMAGED)?
            .file_name()
            .to_string_lossy()
            .into_owned();
        if !record_name(&name) {
            continue;
        }
        let data = ws.read(&name)?;
        let row = json!({"name":name,"text":data,"sha256":digest(data.as_bytes())});
        bytes += row.to_string().len() + 1;
        if bytes > MAX_BACKUP - 256 {
            return Err(DAMAGED);
        }
        files.push(row);
    }
    if files.is_empty() {
        return Err("Yedeklenecek kayıt yok.");
    }
    let count = files.len();
    let raw = json!({"version":1,"format":"EminHub-Vault","files":files}).to_string();
    save_new(&out, raw.as_bytes())?;
    Ok(count)
}
pub fn restore(source: &Path, dest: &Path) -> Result<usize> {
    use std::io::Read;
    if dest.exists() {
        return Err("Yeni bir klasör gerekli.");
    }
    let mut raw = Vec::new();
    fs::File::open(source)
        .and_then(|f| f.take(MAX_BACKUP as u64 + 1).read_to_end(&mut raw))
        .map_err(|_| DAMAGED)?;
    if raw.len() > MAX_BACKUP {
        return Err(DAMAGED);
    }
    let v: Value = serde_json::from_slice(&raw).map_err(|_| DAMAGED)?;
    let files = v["files"].as_array().ok_or(DAMAGED)?;
    if v["version"].as_u64() != Some(1)
        || v["format"] != "EminHub-Vault"
        || !(1..=10000).contains(&files.len())
    {
        return Err(DAMAGED);
    }
    let output = std::path::absolute(dest).map_err(|_| DAMAGED)?;
    let stage = tempfile::tempdir_in(output.parent().ok_or(DAMAGED)?).map_err(|_| DAMAGED)?;
    for row in files {
        let name = row["name"].as_str().ok_or(DAMAGED)?;
        let text = row["text"].as_str().ok_or(DAMAGED)?;
        if !record_name(name)
            || text.len() > 1048576
            || text.contains('\0')
            || row["sha256"] != digest(text.as_bytes())
        {
            return Err(DAMAGED);
        }
        save_new(&stage.path().join(name), text.as_bytes())?;
    }
    // On Windows rename of a directory fails if the destination directory already exists.
    fs::rename(stage.path(), output).map_err(|_| "Yeni bir klasör seç.")?;
    let _ = stage.keep();
    Ok(files.len())
}
#[cfg(test)]
mod backups {
    use super::*;
    #[test]
    fn round_trip_and_no_overwrite() {
        let tmp = tempfile::tempdir().unwrap();
        let d = tmp.path();
        let root = d.join("in");
        let target = d.join("out");
        let path = d.join("backup.json");
        let n = capture(
            &root,
            &json!({"kind":"task","title":"Başlık","body":"Görev"}),
        )
        .unwrap();
        let bytes = fs::read(root.join(&n)).unwrap();
        complete(&root, &n, &digest(&bytes)).unwrap();
        fs::write(root.join("private.md"), "unknown").unwrap();
        assert_eq!(backup(&root, &path).unwrap(), 2);
        assert!(backup(&root, &path).is_err());
        assert_eq!(restore(&path, &target).unwrap(), 2);
        assert!(!target.join("private.md").exists());
        assert!(restore(&path, &target).is_err());
        assert_eq!(browse(&target, "", "done").unwrap()["matched"], 1);
        assert_eq!(fs::read(target.join(n)).unwrap(), bytes)
    }
    #[test]
    fn rejects_path_traversal_and_bad_checksum() {
        let tmp = tempfile::tempdir().unwrap();
        let p = tmp.path().join("x.json");
        let dest = tmp.path().join("out");
        for (name, hash) in [
            ("../bad.md", digest(b"hello")),
            (
                "EH-00000000000000000000-note-aaaaaaaaaaaa.md",
                "0".repeat(64),
            ),
        ] {
            fs::write(&p,json!({"format":"EminHub-Vault","version":1,"files":[{"name":name,"text":"hello","sha256":hash}]}).to_string()).unwrap();
            assert!(restore(&p, &dest).is_err());
            assert!(!dest.exists());
            assert!(!tmp.path().join("bad.md").exists())
        }
    }
    #[test]
    fn pages() {
        let d = tempfile::tempdir().unwrap();
        for i in 0..51 {
            capture(
                d.path(),
                &json!({"kind":"note","body":"b","title":i.to_string()}),
            )
            .unwrap();
        }
        let p = page(d.path(), "", "all", 50).unwrap();
        assert_eq!(p["rows"].as_array().unwrap().len(), 1);
        assert_eq!(p["matched"], 51);
    }
}
