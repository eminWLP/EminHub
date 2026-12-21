use crate::{
    Result,
    search::{fold, rank},
};
use rusqlite::Connection;
use serde_json::{Value, json};
use std::path::Path;
const BAD: &str = "Not veritabanı açılamadı veya biçimi uyumsuz.";
const SCHEMA_ERROR: &str = "Not veritabanının şema sürümü desteklenmiyor. Veriler değiştirilmedi.";
const CURRENT_SCHEMA_VERSION: i64 = 1;
pub struct Notes(Connection);
impl Notes {
    fn version(db: &Connection) -> Result<i64> {
        let version = db
            .query_row("PRAGMA user_version", [], |r| r.get(0))
            .map_err(|_| BAD)?;
        if !(0..=CURRENT_SCHEMA_VERSION).contains(&version) {
            return Err(SCHEMA_ERROR);
        }
        Ok(version)
    }
    fn validate(db: &Connection) -> Result<()> {
        let other:i64=db.query_row("SELECT count(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND NOT(type='table' AND name IN ('notes','import_copies') AND sql NOT LIKE 'CREATE VIRTUAL%')",[],|r|r.get(0)).map_err(|_|BAD)?;
        if other != 0 {
            return Err(BAD);
        }
        let shape:String=db.query_row("SELECT group_concat(name||':'||upper(type)||':'||[notnull]||':'||pk,',') FROM pragma_table_info('notes')",[],|r|r.get(0)).map_err(|_|BAD)?;
        if shape != "id:INTEGER:0:1,content:TEXT:1:0,created_at:TEXT:1:0" {
            return Err(BAD);
        }
        let copies:Option<String>=db.query_row("SELECT group_concat(name||':'||upper(type)||':'||pk,',') FROM pragma_table_info('import_copies')",[],|r|r.get(0)).map_err(|_|BAD)?;
        if copies
            .as_deref()
            .is_some_and(|s| s != "backup:TEXT:1,source:INTEGER:2,target:INTEGER:0")
        {
            return Err(BAD);
        }
        Ok(())
    }
    pub fn read_only(path: &Path) -> Result<Self> {
        let db = Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
            .map_err(|_| BAD)?;
        db.execute_batch("PRAGMA trusted_schema=OFF")
            .map_err(|_| BAD)?;
        // Version zero is the original unnumbered schema. Validate its shape below.
        Self::version(&db)?;
        Self::validate(&db)?;
        Ok(Self(db))
    }
    pub fn open(path: &Path) -> Result<Self> {
        let db = Connection::open(path).map_err(|_| BAD)?;
        db.execute_batch("PRAGMA trusted_schema=OFF; BEGIN IMMEDIATE;")
            .map_err(|_| BAD)?;
        let version = Self::version(&db)?;
        let count:i64=db.query_row("SELECT count(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND NOT(type='table' AND name IN ('notes','import_copies'))",[],|r|r.get(0)).map_err(|_|BAD)?;
        if count != 0 {
            return Err(BAD);
        }
        db.execute_batch("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,content TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)").map_err(|_|BAD)?;
        Self::validate(&db)?;
        if version == 0 {
            db.pragma_update(None, "user_version", CURRENT_SCHEMA_VERSION)
                .map_err(|_| BAD)?;
        }
        db.execute_batch("COMMIT").map_err(|_| BAD)?;
        Ok(Self(db))
    }
    pub fn add(&self, s: &str) -> Result<i64> {
        if Self::version(&self.0)? != CURRENT_SCHEMA_VERSION {
            return Err(SCHEMA_ERROR);
        }
        let s = s.trim();
        if s.is_empty() || s.chars().count() > 100000 {
            return Err("Not 1–100000 karakter olmalı.");
        }
        self.0
            .execute("INSERT INTO notes(content) VALUES(?1)", [s])
            .map_err(|_| BAD)?;
        Ok(self.0.last_insert_rowid())
    }
    pub fn find(&self, q: &str, ranked: bool) -> Result<Vec<Value>> {
        if q.chars().count() > 4096 {
            return Err("Sorgu en fazla 4096 karakter olabilir.");
        }
        let mut stmt = self
            .0
            .prepare("SELECT id,content,created_at FROM notes ORDER BY id DESC")
            .map_err(|_| BAD)?;
        let mut rows = stmt.query([]).map_err(|_| BAD)?;
        let mut out = Vec::new();
        let needle = fold(q);
        let use_rank = ranked && !needle.is_empty();
        let mut bytes = 0;
        while let Some(r) = rows.next().map_err(|_| BAD)? {
            let content: String = r.get(1).map_err(|_| BAD)?;
            if !use_rank && !fold(&content).contains(&needle) {
                continue;
            }
            bytes += content.len();
            if bytes > 4000000 {
                break;
            }
            out.push(json!({"id":r.get::<_,i64>(0).map_err(|_|BAD)?,"content":content,"created_at":r.get::<_,String>(2).map_err(|_|BAD)?}));
            if out.len() >= if use_rank { 1000 } else { 50 } {
                break;
            }
        }
        if use_rank {
            rank(q, &mut out, "content", 20)
        }
        Ok(out)
    }
    pub fn backup(&self) -> Result<Value> {
        let mut stmt = self
            .0
            .prepare("SELECT id,content,created_at FROM notes ORDER BY id")
            .map_err(|_| BAD)?;
        let mut rows = stmt.query([]).map_err(|_| BAD)?;
        let mut notes = Vec::new();
        let mut size = 32;
        while let Some(r) = rows.next().map_err(|_| BAD)? {
            let row = json!({"id":r.get::<_,i64>(0).map_err(|_|BAD)?,"content":r.get::<_,String>(1).map_err(|_|BAD)?,"created_at":r.get::<_,String>(2).map_err(|_|BAD)?});
            size += row.to_string().len() + 1;
            if size > 4194304 || notes.len() >= 10000 {
                return Err("Yedek sınırı aşıldı.");
            }
            notes.push(row)
        }
        Ok(json!({"version":1,"notes":notes}))
    }
}
#[test]
fn roundtrip() {
    let dir = tempfile::tempdir().unwrap();
    let p = dir.path().join("notes.sqlite3");
    let db = Notes::open(&p).unwrap();
    assert!(db.add(" ").is_err());
    db.add("IŞIK").unwrap();
    drop(db);
    let db = Notes::open(&p).unwrap();
    assert_eq!(db.find("ışık", true).unwrap().len(), 1);
    assert_eq!(db.backup().unwrap()["notes"][0]["content"], "IŞIK");
}
#[test]
fn reject_other() {
    let d = tempfile::tempdir().unwrap();
    let p = d.path().join("other");
    Connection::open(&p)
        .unwrap()
        .execute_batch("CREATE TABLE x(a)")
        .unwrap();
    assert!(Notes::open(&p).is_err())
}

#[test]
fn future_schema_is_never_opened_or_modified() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("future.db");
    {
        let db = Notes::open(&path).unwrap();
        db.add("original").unwrap();
        db.0.execute_batch("PRAGMA user_version=999").unwrap();
    }
    assert!(Notes::read_only(&path).is_err());
    assert!(Notes::open(&path).is_err());
    let db = Connection::open(&path).unwrap();
    assert_eq!(
        db.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
            .unwrap(),
        999
    );
    assert_eq!(
        db.query_row("SELECT content FROM notes", [], |r| r.get::<_, String>(0))
            .unwrap(),
        "original"
    );
    assert_eq!(
        db.query_row("SELECT count(*) FROM notes", [], |r| r.get::<_, i64>(0))
            .unwrap(),
        1
    );
}

// Restore into a new verified SQLite database only. Never merge into a live database.
pub fn restore(backup: &Path, destination: &Path) -> Result<Value> {
    use std::{collections::HashSet, fs::File, io::Read};
    const INVALID: &str = "Not yedeği geçersiz veya çok büyük.";
    let mut raw = vec![];
    File::open(backup)
        .and_then(|f| f.take(4194305).read_to_end(&mut raw))
        .map_err(|_| INVALID)?;
    if raw.len() > 4194304 {
        return Err(INVALID);
    }
    let data: Value = serde_json::from_slice(&raw).map_err(|_| INVALID)?;
    let rows = data["notes"].as_array().ok_or(INVALID)?;
    if data["version"].as_u64() != Some(1)
        || data.as_object().is_none_or(|o| o.len() != 2)
        || rows.len() > 10000
    {
        return Err(INVALID);
    }
    let mut ids = HashSet::new();
    for row in rows {
        let id = row["id"].as_i64().ok_or(INVALID)?;
        let content = row["content"].as_str().ok_or(INVALID)?;
        if id < 1
            || !ids.insert(id)
            || content.trim().is_empty()
            || content.chars().count() > 100000
            || !row["created_at"].is_string()
            || row.as_object().is_none_or(|o| o.len() != 3)
        {
            return Err(INVALID);
        }
    }
    let target = std::path::absolute(destination).map_err(|_| BAD)?;
    if target.exists()
        || !matches!(
            target.extension().and_then(|s| s.to_str()),
            Some("db" | "sqlite" | "sqlite3")
        )
    {
        return Err("Yeni bir SQLite dosyası seç.");
    }
    let tmp = tempfile::NamedTempFile::new_in(target.parent().ok_or(BAD)?).map_err(|_| BAD)?;
    {
        let mut db = Notes::open(tmp.path())?;
        let tx = db.0.transaction().map_err(|_| BAD)?;
        for row in rows {
            tx.execute(
                "INSERT INTO notes(id,content,created_at) VALUES (?1,?2,?3)",
                rusqlite::params![
                    row["id"].as_i64(),
                    row["content"].as_str(),
                    row["created_at"].as_str()
                ],
            )
            .map_err(|_| BAD)?;
        }
        tx.commit().map_err(|_| BAD)?;
    }
    tmp.persist_noclobber(target).map_err(|_| BAD)?;
    Ok(json!({"restored":rows.len()}))
}
#[test]
fn restore_only_new() {
    let tmp = tempfile::tempdir().unwrap();
    let p = tmp.path().join("new.db");
    let b = tmp.path().join("notes.json");
    let row = json!({"id":1,"content":"örnek","created_at":"2026-01-01"});
    std::fs::write(&b, json!({"version":1,"notes":[row,row]}).to_string()).unwrap();
    assert!(restore(&b, &p).is_err());
    assert!(!p.exists());
    std::fs::write(&b, json!({"version":1,"notes":[row]}).to_string()).unwrap();
    restore(&b, &p).unwrap();
    assert!(restore(&b, &p).is_err());
    assert_eq!(
        Notes::read_only(&p).unwrap().backup().unwrap()["notes"][0],
        row
    );
}
