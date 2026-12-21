use crate::{Result, digest, model, workspace::Workspace};
use rusqlite::{Connection, OpenFlags, params};
use serde_json::{Value, json};
use std::{collections::HashMap, path::Path};
const BAD: &str = "Dizin eksik, geçersiz veya seçilen çalışma alanı ve modelle uyumsuz.";
fn chunks(text: &str) -> Vec<(usize, String)> {
    let chars: Vec<_> = text.chars().collect();
    let mut result = Vec::new();
    let mut line = 1;
    for start in (0..chars.len()).step_by(1100) {
        let s: String = chars[start..(start + 1200).min(chars.len())]
            .iter()
            .collect();
        if !s.trim().is_empty() {
            result.push((line, s))
        }
        line += chars[start..(start + 1100).min(chars.len())]
            .iter()
            .filter(|&&c| c == '\n')
            .count()
    }
    result
}
fn cosine(x: &[f64], y: &[f64]) -> Result<f64> {
    if x.is_empty() || x.len() != y.len() || x.len() > 4096 {
        return Err(BAD);
    }
    let dot = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(p, q)| p * q).sum::<f64>();
    let denom = dot(x, x).sqrt() * dot(y, y).sqrt();
    let score = dot(x, y) / denom;
    if !score.is_finite() || !denom.is_finite() {
        return Err(BAD);
    }
    Ok(score)
}
pub fn build(ws: &Workspace, path: &Path, name: &str) -> Result<Value> {
    let hash = model::fingerprint(name)?;
    build_with(ws, path, name, &hash, None, |inputs| {
        model::embed(name, inputs, &hash)
    })
}
pub fn refresh(ws: &Workspace, path: &Path, name: &str, old: &Path) -> Result<Value> {
    let hash = model::fingerprint(name)?;
    build_with(ws, path, name, &hash, Some(old), |inputs| {
        model::embed(name, inputs, &hash)
    })
}
fn build_with(
    ws: &Workspace,
    path: &Path,
    name: &str,
    hash: &str,
    old: Option<&Path>,
    embed: impl Fn(&[&str]) -> Result<Vec<Vec<f64>>>,
) -> Result<Value> {
    let path = std::path::absolute(path).map_err(|_| BAD)?;
    let parent = path.parent().ok_or(BAD)?.canonicalize().map_err(|_| BAD)?;
    if parent.starts_with(&ws.0) || path.exists() {
        return Err("Çalışma alanı dışında yeni bir dizin dosyası seç.");
    }
    let tmp = tempfile::NamedTempFile::new_in(parent).map_err(|_| BAD)?;
    let mut db = Connection::open(tmp.path()).map_err(|_| BAD)?;
    let tx = db.transaction().map_err(|_| BAD)?;
    tx.execute_batch("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
 CREATE TABLE chunks(path TEXT NOT NULL,ordinal INTEGER NOT NULL,line INTEGER NOT NULL,digest TEXT NOT NULL,content TEXT NOT NULL,vector TEXT NOT NULL,PRIMARY KEY(path,ordinal));").map_err(|_|BAD)?;
    let mut count = 0;
    let mut width = 0;
    let mut files = 0;
    let mut reused = 0;
    let previous = if let Some(file) = old {
        let db = open_index(ws, file, name, hash)?;
        Some(db)
    } else {
        None
    };
    let (list, limited) = ws.list_with_status(50);
    if limited {
        return Err(
            "Dizin taraması eksik kaldı. En fazla 50 metin dosyalı daha dar bir klasör seç.",
        );
    }
    for file in list {
        let p = file["path"].as_str().ok_or(BAD)?;
        let text = ws.read(p)?;
        let pieces = chunks(&text);
        if pieces.is_empty() {
            continue;
        }
        if count + pieces.len() > 1000 {
            return Err("1000 parça sınırı aşıldı.");
        }
        let key = digest(text.as_bytes());
        for (batch, group) in pieces.chunks(8).enumerate() {
            let inputs: Vec<_> = group.iter().map(|(_, s)| s.as_str()).collect();
            let mut vectors = Vec::new();
            if let Some(previous) = &previous {
                for (j, (line, s)) in group.iter().enumerate() {
                    use rusqlite::OptionalExtension;
                    let raw:Option<String>=previous.query_row("SELECT vector FROM chunks WHERE path=? AND ordinal=? AND line=? AND digest=? AND content=? AND length(vector)<262144",params![p,(batch*8+j) as i64,*line as i64,key,s],|r|r.get(0)).optional().map_err(|_|BAD)?;
                    if let Some(raw) = raw {
                        vectors.push(serde_json::from_str::<Vec<f64>>(&raw).map_err(|_| BAD)?)
                    } else {
                        break;
                    }
                }
            }
            if vectors.len() != inputs.len() {
                vectors = embed(&inputs)?
            } else {
                reused += vectors.len()
            }

            if vectors.len() != group.len() {
                return Err(BAD);
            }
            for (j, ((line, s), vec)) in group.iter().zip(vectors).enumerate() {
                cosine(&vec, &vec)?;
                if width != 0 && width != vec.len() {
                    return Err(BAD);
                }
                width = vec.len();
                tx.execute(
                    "INSERT INTO chunks VALUES(?,?,?,?,?,?)",
                    params![
                        p,
                        (batch * 8 + j) as i64,
                        *line as i64,
                        key,
                        s,
                        json!(vec).to_string()
                    ],
                )
                .map_err(|_| BAD)?;
                count += 1;
            }
        }
        if ws.read(p)? != text {
            return Err("Kaynak dosya değişti.");
        }
        files += 1;
    }
    if count == 0 {
        return Err("Dizine eklenebilecek metin bulunamadı.");
    }
    for (k, v) in [
        ("root", ws.root_name()),
        ("model", name.into()),
        ("model_digest", hash.into()),
        ("dimensions", width.to_string()),
    ] {
        tx.execute("INSERT INTO metadata VALUES(?,?)", params![k, v])
            .map_err(|_| BAD)?;
    }
    tx.commit().map_err(|_| BAD)?;
    drop(db);
    tmp.persist_noclobber(path).map_err(|_| BAD)?;
    Ok(json!({"files":files,"chunks":count,"dimensions":width,"reused":reused}))
}
pub fn query(
    ws: &Workspace,
    path: &Path,
    name: &str,
    text: &str,
    hybrid: bool,
) -> Result<Vec<Value>> {
    if text.trim().is_empty() || text.chars().count() > 4000 {
        return Err("Sorgu 1–4000 karakter olmalı.");
    }
    let hash = model::fingerprint(name)?;
    let vec = model::embed(name, &[text], &hash)?.remove(0);
    let rows = lookup(ws, path, name, &hash, &vec)?;
    if !hybrid {
        return Ok(rows);
    }
    Ok(fuse(ws.search(text, 20, true)?, rows))
}
fn lookup(ws: &Workspace, path: &Path, name: &str, hash: &str, q: &[f64]) -> Result<Vec<Value>> {
    let db = open_index(ws, path, name, hash)?;
    let width: String = db
        .query_row(
            "SELECT value FROM metadata WHERE key='dimensions'",
            [],
            |r| r.get(0),
        )
        .map_err(|_| BAD)?;
    if width != q.len().to_string() {
        return Err(BAD);
    }
    score_rows(ws, &db, q)
}
fn open_index(ws: &Workspace, path: &Path, name: &str, hash: &str) -> Result<Connection> {
    if path.metadata().map_err(|_| BAD)?.len() > 160 * 1024 * 1024 {
        return Err(BAD);
    }
    let db =
        Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).map_err(|_| BAD)?;
    db.execute_batch("PRAGMA trusted_schema=OFF; BEGIN;")
        .map_err(|_| BAD)?;
    for table in ["metadata", "chunks"] {
        let n:i64=db.query_row("SELECT count(*) FROM sqlite_master WHERE name=? AND type='table' AND sql NOT LIKE 'CREATE VIRTUAL%'",[table],|r|r.get(0)).map_err(|_|BAD)?;
        if n != 1 {
            return Err(BAD);
        }
    }
    for (k, v) in [
        ("root", ws.root_name()),
        ("model", name.into()),
        ("model_digest", hash.into()),
    ] {
        let s: String = db
            .query_row("SELECT value FROM metadata WHERE key=?", [k], |r| r.get(0))
            .map_err(|_| BAD)?;
        if v != s {
            return Err(BAD);
        }
    }
    Ok(db)
}
fn score_rows(ws: &Workspace, db: &Connection, q: &[f64]) -> Result<Vec<Value>> {
    let mut stmt=db.prepare("SELECT path,ordinal,line,digest,content,vector FROM chunks ORDER BY path,ordinal LIMIT 1001").map_err(|_|BAD)?;
    let mut cursor = stmt.query([]).map_err(|_| BAD)?;
    let mut rows = Vec::new();
    let mut current = String::new();
    let mut pieces = Vec::new();
    let mut expected = String::new();
    let mut n = 0;
    let mut files = 0;
    while let Some(r) = cursor.next().map_err(|_| BAD)? {
        n += 1;
        if n > 1000 {
            return Err(BAD);
        }
        let p: String = r.get(0).map_err(|_| BAD)?;
        if p != current {
            files += 1;
            if files > 50 {
                return Err(BAD);
            }
            current = p.clone();
            pieces.clear();
            expected.clear();
            if let Ok(data) = ws.read(&p) {
                expected = digest(data.as_bytes());
                pieces = chunks(&data)
            }
        }
        if expected.is_empty() || r.get::<_, String>(3).map_err(|_| BAD)? != expected {
            continue;
        }
        let ord: i64 = r.get(1).map_err(|_| BAD)?;
        let (line, s) = pieces.get(ord as usize).ok_or(BAD)?;
        if *line as i64 != r.get::<_, i64>(2).map_err(|_| BAD)?
            || s != &r.get::<_, String>(4).map_err(|_| BAD)?
        {
            return Err(BAD);
        }
        let data: String = r.get(5).map_err(|_| BAD)?;
        if data.len() > 131072 {
            return Err(BAD);
        }
        let vector: Vec<f64> = serde_json::from_str(&data).map_err(|_| BAD)?;
        let score = cosine(q, &vector)?;
        rows.push(json!({"path":p,"line":line,"text":s.chars().take(500).collect::<String>(),"score":score}));
    }
    sort(&mut rows);
    Ok(rows)
}
fn sort(rows: &mut Vec<Value>) {
    rows.sort_by(|a, b| {
        b["score"]
            .as_f64()
            .unwrap_or(f64::NEG_INFINITY)
            .total_cmp(&a["score"].as_f64().unwrap_or(f64::NEG_INFINITY))
            .then(a["path"].as_str().cmp(&b["path"].as_str()))
            .then(a["line"].as_u64().cmp(&b["line"].as_u64()))
    });
    rows.truncate(20);
}
fn fuse(lex: Vec<Value>, semantic: Vec<Value>) -> Vec<Value> {
    let mut merged = HashMap::new();
    for (source, rows) in [("text", lex), ("semantic", semantic)] {
        for (pos, mut row) in rows.into_iter().enumerate() {
            if !row.is_object() {
                continue;
            }
            let key = (row["path"].to_string(), row["line"].to_string());
            row["score"] = json!(0.0);
            row["sources"] = json!([]);
            let item = merged.entry(key).or_insert(row);
            if let Some(sources) = item["sources"].as_array_mut()
                && !sources.iter().any(|s| s == source)
            {
                sources.push(json!(source));
                item["score"] =
                    json!(item["score"].as_f64().unwrap_or_default() + 1. / (61. + pos as f64));
            }
        }
    }
    let mut result = merged.into_values().collect();
    sort(&mut result);
    result
}
#[test]
fn index() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("root");
    std::fs::create_dir(&root).unwrap();
    let ws = Workspace::new(&root).unwrap();
    let path = d.path().join("index.db");
    let f = root.join("a.md");
    std::fs::write(&f, "Örnek metin").unwrap();
    build_with(&ws, &path, "test", "hash", None, |_| Ok(vec![vec![1., 2.]])).unwrap();
    let refresh = d.path().join("refresh.db");
    let info = build_with(&ws, &refresh, "test", "hash", Some(&path), |_| {
        panic!("unchanged text")
    })
    .unwrap();
    assert_eq!(info["reused"], 1);
    let rows = lookup(&ws, &path, "test", "hash", &[1., 2.]).unwrap();
    assert_eq!(rows.len(), 1);
    assert_eq!(
        fuse(ws.search("örnek", 20, true).unwrap(), rows)[0]["sources"],
        json!(["text", "semantic"])
    );
    assert!(lookup(&ws, &path, "test", "changed", &[1., 2.]).is_err());
    std::fs::write(f, "changed").unwrap();
    assert!(
        lookup(&ws, &path, "test", "hash", &[1., 2.])
            .unwrap()
            .is_empty()
    );
}
#[test]
fn boundaries() {
    assert!(cosine(&[0.], &[1.]).is_err());
    assert!(cosine(&[1., 2.], &[1.]).is_err());
    let split = chunks(&format!("a\n{}", "ğ".repeat(1220)));
    assert_eq!(split[1].0, 2);
    assert_eq!(split[0].1.chars().count(), 1200);
}

#[test]
fn rejects_incomplete_file_inventory_before_embedding() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path().join("project");
    std::fs::create_dir(&root).unwrap();
    for i in 0..51 {
        std::fs::write(root.join(format!("{i}.md")), "text").unwrap();
    }
    let ws = Workspace::new(&root).unwrap();
    let destination = dir.path().join("index.db");
    assert!(
        build_with(&ws, &destination, "test", "hash", None, |_| {
            panic!("Incomplete inventory must not be embedded")
        })
        .is_err()
    );
    assert!(!destination.exists());
}
