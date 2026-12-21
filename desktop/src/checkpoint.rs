use crate::{Result, digest, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    collections::HashSet,
    io::{Read, Write},
    path::Path,
};

const LIMIT: u64 = 6 * 1024 * 1024;
const BAD: &str = "Geçersiz anlık görüntü veya çalışma alanı.";
pub fn save_new(target: &Path, raw: &[u8]) -> Result<()> {
    let dir = target.parent().ok_or(BAD)?;
    let dir = if dir.as_os_str().is_empty() {
        Path::new(".")
    } else {
        dir
    };
    let mut tmp =
        tempfile::NamedTempFile::new_in(dir).map_err(|_| "Geçici dosya oluşturulamadı.")?;
    tmp.write_all(raw)
        .and_then(|_| tmp.as_file().sync_all())
        .map_err(|_| "Yedek yazılamadı.")?;
    tmp.persist_noclobber(target)
        .map_err(|_| "Yeni bir dosya adı seç.")?;
    Ok(())
}
fn unique(seen: &mut HashSet<String>, path: &str) -> Result<()> {
    if !seen.insert(path.to_lowercase().replace('/', "\\")) {
        return Err("Yinelenen dosya.");
    }
    Ok(())
}
pub fn create(ws: &Workspace, paths: &[String], output: &Path) -> Result<Value> {
    if !(1..=5).contains(&paths.len()) {
        return Err("1–5 dosya seç.");
    }
    let target = std::path::absolute(output).map_err(|_| BAD)?;
    if target
        .parent()
        .ok_or(BAD)?
        .canonicalize()
        .map_err(|_| BAD)?
        .starts_with(&ws.0)
    {
        return Err("Yedeği çalışma alanı dışında sakla.");
    }
    let mut seen = HashSet::new();
    let mut entries = vec![];
    for name in paths {
        unique(&mut seen, name)?;
        let content = ws.read(name)?;
        entries.push(json!({"path":name,"sha256":digest(content.as_bytes()),"content":content}));
    }
    let raw = json!({"version":1,"root":ws.root_name(),"files":entries}).to_string();
    if raw.len() as u64 > LIMIT {
        return Err(BAD);
    }
    save_new(&target, raw.as_bytes())?;
    Ok(json!({"files":paths.len(),"sha256":digest(raw.as_bytes())}))
}
pub fn review(ws: &Workspace, source: &Path) -> Result<Value> {
    let mut bytes = vec![];
    std::fs::File::open(source)
        .and_then(|f| f.take(LIMIT + 1).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() as u64 > LIMIT {
        return Err(BAD);
    }
    let data: Value = serde_json::from_slice(&bytes).map_err(|_| BAD)?;
    let entries = data["files"].as_array().ok_or(BAD)?;
    if data["version"].as_u64() != Some(1)
        || data["root"] != ws.root_name()
        || !(1..=5).contains(&entries.len())
    {
        return Err(BAD);
    }
    let mut seen = HashSet::new();
    let mut rows = vec![];
    for entry in entries {
        let path = entry["path"].as_str().ok_or(BAD)?;
        unique(&mut seen, path)?;
        let text = entry["content"].as_str().ok_or(BAD)?;
        if entry["sha256"] != digest(text.as_bytes()) {
            return Err("Yedek özeti eşleşmiyor.");
        }
        let state = match ws.read(path) {
            Ok(s) if s == text => "unchanged",
            Ok(_) => "changed",
            Err(_) => "unavailable",
        };
        rows.push(json!({"path":path,"state":state}));
    }
    Ok(Value::Array(rows))
}

#[test]
fn immutable() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path().join("test");
    std::fs::create_dir(&root).unwrap();
    let p = root.join("a.txt");
    std::fs::write(&p, "\u{feff}ş\r\n").unwrap();
    let w = Workspace::new(&root).unwrap();
    let target = dir.path().join("snap.json");
    let files = ["a.txt".to_string()];
    assert!(create(&w, &files, &root.join("bad.json")).is_err());
    create(&w, &files, &target).unwrap();
    assert!(create(&w, &files, &target).is_err());
    assert_eq!(review(&w, &target).unwrap()[0]["state"], "unchanged");
    std::fs::write(&p, "other").unwrap();
    assert_eq!(review(&w, &target).unwrap()[0]["state"], "changed");
    let raw = std::fs::read_to_string(&target).unwrap().replace('ş', "a");
    std::fs::write(&target, raw).unwrap();
    assert!(review(&w, &target).is_err());
    assert_eq!(std::fs::read_to_string(&p).unwrap(), "other");
}
