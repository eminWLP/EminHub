//! Append-only Studio project snapshots. The UI never supplies a path.
mod backup;

use crate::{Result, checkpoint::save_new, digest, workspace::Workspace};
#[cfg(test)]
use backup::{backup, copy_book, restore};
use backup::{book_dialog, transfer};
use serde_json::{Value, json};
use std::{
    collections::BTreeMap,
    fs,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};

pub fn snapshot(root: &Path) -> Result<Value> {
    backup::snapshot(root)
}

pub fn validate_snapshot(value: &Value) -> Result<()> {
    backup::validate_snapshot(value)
}

pub fn restore_snapshot(value: &Value, dest: &Path) -> Result<()> {
    backup::restore_snapshot(value, dest)
}

const BAD: &str = "Proje kaydı geçersiz veya okunamadı. Projeler klasörünü kontrol et.";
const STALE: &str = "Kayıt değişti. Taslağını kopyala ve projeleri yenile.";
const TOO_LARGE: &str = "Proje kaydı boyut sınırını aşıyor. Metni veya görevleri kısalt.";
const MAX_RECORD_BYTES: usize = 90000;
const FIELDS: [(&str, &str, usize); 5] = [
    ("goal", "Hedef", 1000),
    ("result", "Son doğrulanmış sonuç", 3000),
    ("source", "Kaynak", 1500),
    ("next", "Sıradaki adım", 1000),
    ("notes", "Özel notlar", 5000),
];

fn id_of(v: &Value) -> Result<u64> {
    v["id"]
        .as_u64()
        .filter(|n| *n > 0 && *n <= 9_007_199_254_740_991)
        .ok_or(BAD)
}
fn filename(id: u64, rev: u32) -> String {
    format!("studio-{id}-{rev}.md")
}

pub fn validate_tasks(row: &Value, draft: bool) -> Result<()> {
    let Some(tasks) = row.get("tasks") else {
        return Ok(());
    };
    let items = tasks.as_array().ok_or(BAD)?;
    if items.len() > 40 || tasks.to_string().len() > 32000 {
        return Err("En fazla 40 görev ve toplam 32 kB görev metni kaydedilebilir.");
    }
    for task in items {
        let name = task["name"].as_str().ok_or(BAD)?;
        let proof = task["proof"].as_str().ok_or(BAD)?;
        if task.as_object().map(|o| o.len()) != Some(3)
            || (!draft && name.trim().is_empty())
            || name.encode_utf16().count() > 180
            || proof.encode_utf16().count() > 400
            || name.contains(['\r', '\n', '\0'])
            || proof.contains(['\r', '\n', '\0'])
        {
            return Err(BAD);
        }
        match task["state"].as_str() {
            Some("todo" | "doing" | "blocked" | "review") => {}
            Some("done") if draft || !proof.trim().is_empty() => {}
            Some("done") => return Err("Tamamlanan göreve kanıt ekle."),
            _ => return Err(BAD),
        }
    }
    Ok(())
}

fn encode(v: &Value) -> Result<String> {
    let title = v["title"].as_str().ok_or(BAD)?.trim();
    if title.is_empty() || title.chars().count() > 100 || title.contains(['\r', '\n', '\0']) {
        return Err("Proje adını kontrol et.");
    }
    let mut text = format!("# {title}\n");
    for (key, label, max) in FIELDS {
        let value = v[key].as_str().ok_or(BAD)?.trim();
        if value.chars().count() > max || value.contains(['\0', '\r']) {
            return Err(BAD);
        }
        text.push_str(&format!("\n## {label}\n"));
        for line in value.split('\n') {
            text.push_str(&format!("    {line}\n"))
        }
    }
    validate_tasks(v, false)?;
    if let Some(tasks) = v.get("tasks") {
        text.push_str(&format!("\n## Görevler\n\n    {tasks}\n"));
    }
    if text.len() > MAX_RECORD_BYTES {
        return Err(TOO_LARGE);
    }
    Ok(text)
}

fn read(ws: &Workspace, id: u64, rev: u32) -> Result<Value> {
    let name = filename(id, rev);
    let text = ws.read(&name)?;
    let mut v = parse(&text)?;
    v["id"] = json!(id);
    v["rev"] = json!(rev);
    v["hash"] = json!(digest(text.as_bytes()));
    let updated = fs::metadata(ws.0.join(name))
        .and_then(|m| m.modified())
        .map_err(|_| BAD)?;
    v["updated"] = json!(
        updated
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_millis()
    );
    Ok(v)
}

fn parse(text: &str) -> Result<Value> {
    if text.len() > MAX_RECORD_BYTES {
        return Err(BAD);
    }
    let mut lines = text.split_terminator('\n').peekable();
    let title = lines.next().and_then(|s| s.strip_prefix("# ")).ok_or(BAD)?;
    let mut v = json!({"title":title});
    for (key, label, _) in FIELDS {
        if lines.next() != Some("") || lines.next() != Some(format!("## {label}").as_str()) {
            return Err(BAD);
        }
        let mut parts = Vec::new();
        while let Some(line) = lines.next_if(|line| line.starts_with("    ")) {
            parts.push(&line[4..])
        }
        v[key] = json!(parts.join("\n"));
    }
    if lines.next() == Some("") && lines.next() == Some("## Görevler") && lines.next() == Some("")
    {
        v["tasks"] = serde_json::from_str(lines.next().ok_or(BAD)?).map_err(|_| BAD)?;
    }
    if encode(&v)? != text {
        return Err(BAD);
    }

    Ok(v)
}

fn index(ws: &Workspace) -> Result<BTreeMap<u64, Vec<u32>>> {
    let mut map = BTreeMap::<u64, Vec<u32>>::new();
    for (i, entry) in fs::read_dir(&ws.0).map_err(|_| BAD)?.enumerate() {
        if i >= 10000 {
            return Err("Proje geçmişi tarama sınırını aştı.");
        }
        let name = entry.map_err(|_| BAD)?.file_name();
        let Some(s) = name.to_str() else { continue };
        let Some(stem) = s
            .strip_prefix("studio-")
            .and_then(|s| s.strip_suffix(".md"))
        else {
            continue;
        };
        let (a, b) = stem.split_once('-').ok_or(BAD)?;
        let id = a.parse().map_err(|_| BAD)?;
        let rev = b.parse().map_err(|_| BAD)?;
        if filename(id, rev) != s || rev == 0 || id == 0 || id > 9_007_199_254_740_991 {
            return Err(BAD);
        }
        map.entry(id).or_default().push(rev);
    }
    for versions in map.values_mut() {
        versions.sort_unstable()
    }
    Ok(map)
}

fn list(root: &Path) -> Result<(Vec<Value>, usize)> {
    if !root.try_exists().map_err(|_| BAD)? {
        return Ok((vec![], 0));
    }
    let ws = Workspace::new(root)?;
    let map = index(&ws)?;
    if map.len() > 200 {
        return Err("200 proje sınırı aşıldı.");
    }
    let mut rows = Vec::new();
    let mut damaged = 0;
    for (id, revs) in map {
        match read(&ws, id, *revs.last().ok_or(BAD)?) {
            Ok(row) => rows.push(row),
            Err(_) => damaged += 1,
        }
    }
    rows.sort_by_key(|v| std::cmp::Reverse((v["updated"].as_u64(), v["id"].as_u64())));
    Ok((rows, damaged))
}

fn history(root: &Path, v: &Value) -> Result<Vec<Value>> {
    let id = id_of(v)?;
    let ws = Workspace::new(root)?;
    let map = index(&ws)?;
    map.get(&id)
        .ok_or(BAD)?
        .iter()
        .rev()
        .take(30)
        .map(|&r| read(&ws, id, r))
        .collect()
}

fn save(root: &Path, v: &Value) -> Result<Value> {
    let body = encode(v)?;
    fs::create_dir_all(root).map_err(|_| BAD)?;
    let ws = Workspace::new(root)?;
    let map = index(&ws)?;
    if map.values().map(Vec::len).sum::<usize>() >= 9999 {
        return Err("Kayıt sınırına ulaşıldı.");
    }
    let (id, rev) = if v.get("id").is_none() {
        if map.len() >= 200 {
            return Err("200 proje sınırına ulaşıldı.");
        }
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| BAD)?
            .as_micros() as u64;
        (now.max(map.keys().next_back().copied().unwrap_or(0) + 1), 1)
    } else {
        let id = id_of(v)?;
        let rev = *map.get(&id).and_then(|r| r.last()).ok_or(STALE)?;
        let last = read(&ws, id, rev)?;
        if last["rev"] != v["rev"] || last["hash"] != v["hash"] {
            return Err(STALE);
        }
        (id, rev.checked_add(1).ok_or(BAD)?)
    };
    save_new(&ws.0.join(filename(id, rev)), body.as_bytes())?;
    let saved = read(&ws, id, rev)?;
    if encode(&saved)? != body {
        return Err(BAD);
    }
    Ok(saved)
}

pub fn handle(root: &Path, cmd: &Value) -> Result<Value> {
    let dir = root.join("StudioProjects");
    match cmd["action"].as_str() {
        Some("list") => {
            let (rows, damaged) = list(&dir)?;
            Ok(json!({"rows":rows,"damaged":damaged}))
        }
        Some("bookBackup") => book_dialog(root, false),
        Some("bookRestore") => book_dialog(root, true),
        Some("backup") => transfer(true, &cmd["record"]),
        Some("restore") => transfer(false, &cmd["record"]),
        Some("history") => Ok(json!(history(&dir, &cmd["record"])?)),
        Some("save") => save(&dir, &cmd["record"]),
        _ => Err(BAD),
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn project() -> Value {
        json!({"title":"İlk iş","result":"İki satır\n## Görev","next":"Dene","notes":"Özel","goal":"Kayıt","source":"Test 1"})
    }

    #[test]
    fn journal_backup_checks_all_versions_before_restore() {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().join("original");
        let first = save(&root, &project()).unwrap();
        save(&root, &first).unwrap();
        let other = save(&root, &project()).unwrap();
        let out = temp.path().join("archive");
        assert_eq!(copy_book(&root, &out, false).unwrap(), 3);
        let restored = temp.path().join("restored");
        assert_eq!(copy_book(&out, &restored, true).unwrap(), 3);
        assert_eq!(history(&restored, &first).unwrap().len(), 2);
        assert_eq!(list(&restored).unwrap().0.len(), 2);
        assert!(copy_book(&out, &root, true).is_err());
        let file = out.join(filename(id_of(&other).unwrap(), 1));
        fs::write(
            file,
            encode(
                &json!({"title":"Diğer","result":"","goal":"","source":"","next":"","notes":""}),
            )
            .unwrap(),
        )
        .unwrap();
        let target = temp.path().join("incomplete");
        assert!(copy_book(&out, &target, true).is_err());
        assert!(!target.exists());
    }
    #[test]
    fn tasks_survive_backup_and_require_evidence() {
        let mut row = project();
        assert_eq!(parse(&encode(&row).unwrap()).unwrap(), row);
        row["tasks"] = json!([{"name":"İlk adım","state":"done","proof":""}]);
        assert!(encode(&row).is_err());
        row["tasks"][0]["proof"] = json!("Test geçti");
        assert_eq!(restore(&backup(&row).unwrap()).unwrap(), row);
        let dir = tempfile::tempdir().unwrap();
        let saved = save(dir.path(), &row).unwrap();
        assert_eq!(saved["tasks"], row["tasks"]);
        row["tasks"][0]["state"] = json!("other");
        assert!(encode(&row).is_err());
    }

    #[test]
    fn reopen_history_conflict_and_isolation() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        let first = save(root, &project()).unwrap();
        assert_eq!(list(root).unwrap().0[0], first);
        assert_eq!(first["result"], project()["result"]);
        let mut edit = first.clone();
        edit["next"] = json!("Yeni görev");
        let second = save(root, &edit).unwrap();
        assert!(save(root, &edit).is_err());
        assert_eq!(history(root, &second).unwrap()[1], first);
        let other = save(root, &project()).unwrap();
        assert_ne!(other["id"], first["id"]);
        assert_eq!(list(root).unwrap().0.len(), 2);
        assert_eq!(history(root, &other).unwrap().len(), 1);
    }

    #[test]
    fn backup_restores_a_separate_draft_and_rejects_corruption() {
        let dir = tempfile::tempdir().unwrap();
        let row = save(dir.path(), &project()).unwrap();
        let data = backup(&row).unwrap();
        let restored = restore(&data).unwrap();
        assert_eq!(restored, project());
        let copy = save(dir.path(), &restored).unwrap();
        assert_ne!(copy["id"], row["id"]);
        assert!(restore(&data.replace("Dene", "Farklı")).is_err());
        assert!(restore("invalid").is_err());
    }

    #[test]
    fn damaged_latest_snapshot_does_not_block_unrelated_projects() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        let old = save(root, &project()).unwrap();
        let latest = save(root, &old).unwrap();
        let other = save(root, &project()).unwrap();
        fs::write(
            root.join(filename(id_of(&latest).unwrap(), 2)),
            "incomplete",
        )
        .unwrap();
        let (available, damaged) = list(root).unwrap();
        assert_eq!(available, vec![other]);
        assert_eq!(damaged, 1);
        assert!(save(root, &old).is_err());
    }

    #[test]
    fn oversized_record_is_rejected_before_writing_or_backing_up() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        let first = save(root, &project()).unwrap();
        let mut oversized = first.clone();
        let multiline = |n: usize| format!("ğ{}ğ", "\n".repeat(n));
        oversized["goal"] = json!(multiline(998));
        oversized["result"] = json!(multiline(2998));
        oversized["source"] = json!(multiline(1498));
        oversized["next"] = json!(multiline(998));
        oversized["notes"] = json!(multiline(4998));
        oversized["title"] = json!("😀".repeat(100));
        let mut tasks =
            vec![json!({"name": "ğ".repeat(180), "state": "done", "proof": "ğ".repeat(400)}); 26];
        tasks.push(json!({"name": "ğ".repeat(180), "state": "done", "proof": "a".repeat(400)}));
        let used = json!(tasks).to_string().len();
        let overhead = json!([{"name": "", "state": "todo", "proof": ""}])
            .to_string()
            .len()
            - 1;
        let pad = 32000 - used - overhead;
        tasks.push(json!({"name": "a".repeat(pad), "state": "todo", "proof": ""}));
        oversized["tasks"] = json!(tasks);
        // Confirm the record passes field and task validation on its own and exceeds MAX_RECORD_BYTES.
        assert!(validate_tasks(&oversized, false).is_ok());
        assert_eq!(oversized["tasks"].to_string().len(), 32000);
        assert!(save(root, &oversized).is_err());
        assert_eq!(save(root, &oversized).unwrap_err(), TOO_LARGE);
        assert_eq!(backup(&oversized).unwrap_err(), TOO_LARGE);
        let (rows, damaged) = list(root).unwrap();
        assert_eq!(rows, vec![first]);
        assert_eq!(damaged, 0);
        assert_eq!(fs::read_dir(root).unwrap().count(), 1);
    }

    #[test]
    fn refuse_invalid_or_externally_changed_records() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        assert!(save(root, &json!({"title":" "})).is_err());
        assert!(history(root, &json!({"id":"../outside"})).is_err());
        let first = save(root, &project()).unwrap();
        let file = std::fs::read_dir(root)
            .unwrap()
            .next()
            .unwrap()
            .unwrap()
            .path();
        let body = std::fs::read_to_string(&file).unwrap();
        std::fs::write(file, body.replace("Dene", "Değişti")).unwrap();
        assert!(save(root, &first).is_err());
    }
}
