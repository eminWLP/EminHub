//! Last completed search and a resumable, project-bound local cursor.
use crate::{
    Result, digest,
    search::{fold, fold_into, matched_excerpt},
    workspace::{Workspace, checked_file, safe},
};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use serde_json::{Value, json};
use std::{
    io::Read,
    path::Path,
    sync::atomic::{AtomicBool, Ordering},
};

const DB: &str = "Yerel araştırma kaydı açılamadı veya bozuk.";
const OLD: &str = "Başka bir pencere kaydı değiştirdi. Son kaydı yeniden aç.";
const ROOT: &str = "Proje değişti. Klasörü yeniden seç.";
const STOP: &str = "Arama iptal edildi. Son kayıt korundu.";
const MAX: u64 = 1024 * 1024;
const LIMIT: usize = 20;

fn check(ws: &Workspace, key: &str, cancel: &AtomicBool) -> Result<()> {
    if cancel.load(Ordering::Acquire) {
        return Err(STOP);
    }
    if ws.project_key()? != key {
        return Err(ROOT);
    }
    Ok(())
}

// Hold the engine directory and database name against ordinary Windows rename
// until SQLite has closed. Sidecars still belong to SQLite's own lifecycle.
struct Store {
    db: Connection,
    _pins: Vec<std::fs::File>,
}
impl std::ops::Deref for Store {
    type Target = Connection;
    fn deref(&self) -> &Connection {
        &self.db
    }
}
impl std::ops::DerefMut for Store {
    fn deref_mut(&mut self) -> &mut Connection {
        &mut self.db
    }
}
fn connect(base: &Path) -> Result<Store> {
    connect_checked(base, true)
}
fn connect_checked(base: &Path, retry: bool) -> Result<Store> {
    use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
    use windows_sys::Win32::Storage::FileSystem::{
        FILE_ATTRIBUTE_REPARSE_POINT, FILE_FLAG_BACKUP_SEMANTICS, FILE_FLAG_OPEN_REPARSE_POINT,
        FILE_SHARE_READ, FILE_SHARE_WRITE,
    };
    if !base.is_absolute() {
        return Err(DB);
    }
    let dir = base.join("EminHub").join("Research");
    for p in dir.ancestors() {
        if p.try_exists().map_err(|_| DB)? && !safe(p) {
            return Err(DB);
        }
    }
    std::fs::create_dir_all(&dir).map_err(|_| DB)?;
    let mut pins = Vec::new();
    for directory in [base, &base.join("EminHub"), &dir] {
        let pin = std::fs::File::options()
            .access_mode(0)
            .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(directory)
            .map_err(|_| DB)?;
        let meta = pin.metadata().map_err(|_| DB)?;
        if !meta.is_dir() || meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(DB);
        }
        pins.push(pin);
    }
    let dir = dir.canonicalize().map_err(|_| DB)?;
    let primary = dir.join("tasks.sqlite3");
    let mut options = std::fs::File::options();
    options
        .read(true)
        .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    let pin = match options.open(&primary) {
        Ok(f) => f,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            match options.write(true).create_new(true).open(&primary) {
                Ok(f) => f,
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                    options.create_new(false).open(&primary).map_err(|_| DB)?
                }
                Err(_) => return Err(DB),
            }
        }
        Err(_) => return Err(DB),
    };
    pins.push(pin);
    for name in [
        "tasks.sqlite3",
        "tasks.sqlite3-journal",
        "tasks.sqlite3-wal",
        "tasks.sqlite3-shm",
    ] {
        let p = dir.join(name);
        match p.symlink_metadata() {
            Ok(_) => {
                // SQLite may unlink its rollback journal between metadata and open.
                // Retry all pins and checks once, before opening any database.
                if checked_file(&p, false, u64::MAX).is_err() {
                    if retry
                        && p != primary
                        && p.symlink_metadata()
                            .is_err_and(|e| e.kind() == std::io::ErrorKind::NotFound)
                    {
                        return connect_checked(base, false);
                    }
                    return Err(DB);
                }
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound && p != primary => {}
            Err(_) => return Err(DB),
        }
    }
    let db = Connection::open(dir.join("tasks.sqlite3")).map_err(|_| DB)?;
    db.busy_timeout(std::time::Duration::from_secs(3))
        .map_err(|_| DB)?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL;")
        .map_err(|_| DB)?;
    progress::migrate(&db)?;
    Ok(Store { db, _pins: pins })
}

mod progress;

#[cfg(test)]
mod storage_checks {
    use super::*;
    use std::fs;
    #[test]
    fn unrelated_valid_database_remains_untouched() {
        for version in [0, 3] {
            let tmp = tempfile::tempdir().unwrap();
            let dir = tmp.path().join("EminHub/Research");
            fs::create_dir_all(&dir).unwrap();
            let path = dir.join("tasks.sqlite3");
            Connection::open(&path)
                .unwrap()
                .execute_batch(&format!(
                    "CREATE TABLE other(val); PRAGMA user_version={version}"
                ))
                .unwrap();
            let before = fs::read(&path).unwrap();
            assert!(connect(tmp.path()).is_err());
            assert_eq!(fs::read(path).unwrap(), before);
        }
    }
    #[test]
    fn pinned_names_and_invalid_sidecars() {
        let tmp = tempfile::tempdir().unwrap();
        let dir = tmp.path().join("EminHub/Research");
        let db = connect(tmp.path()).unwrap();
        let primary = dir.join("tasks.sqlite3");
        assert!(fs::rename(&primary, dir.join("moved.db")).is_err());
        assert!(fs::rename(&dir, tmp.path().join("moved")).is_err());
        drop(db);
        fs::rename(&primary, dir.join("moved.db")).unwrap();
        fs::write(&primary, b"not a valid database").unwrap();
        assert!(connect(tmp.path()).is_err());
        assert_eq!(fs::read(primary).unwrap(), b"not a valid database");
        for suffix in ["-wal", "-shm", "-journal"] {
            let tmp = tempfile::tempdir().unwrap();
            drop(connect(tmp.path()).unwrap());
            let path = tmp
                .path()
                .join(format!("EminHub/Research/tasks.sqlite3{suffix}"));
            fs::create_dir(&path).unwrap();
            assert!(connect(tmp.path()).is_err());
            assert!(path.is_dir());
        }
    }
    #[test]
    #[ignore = "requires NTFS hardlink creation in the disposable fixture"]
    fn reject_linked_database_and_sidecars() {
        for suffix in ["", "-journal", "-wal", "-shm"] {
            let tmp = tempfile::tempdir().unwrap();
            let dir = tmp.path().join("EminHub/Research");
            fs::create_dir_all(&dir).unwrap();
            let outside = tmp.path().join("marker.txt");
            fs::write(&outside, b"protected").unwrap();
            fs::hard_link(&outside, dir.join(format!("tasks.sqlite3{suffix}")))
                .expect("create NTFS link");
            assert!(connect(tmp.path()).is_err());
            assert_eq!(fs::read(outside).unwrap(), b"protected");
        }
    }
}

// The event is strictly metadata. Only the current snapshot retains relative paths.
#[cfg(test)]
fn commit(
    db: &mut Connection,
    key: &str,
    expected: i64,
    snap: &Value,
    guard: impl FnOnce() -> Result<()>,
) -> Result<i64> {
    let hits = snap["rows"].as_array().ok_or(DB)?.len() as i64;
    let tx = db
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(|_| DB)?;
    publish(&tx, key, expected, snap, hits)?;
    guard()?;
    tx.commit().map_err(|_| DB)?;
    Ok(expected + 1)
}
fn publish(
    tx: &rusqlite::Transaction,
    key: &str,
    expected: i64,
    snap: &Value,
    hits: i64,
) -> Result<()> {
    let current = tx
        .query_row("SELECT version FROM task WHERE project=?1", [key], |r| {
            r.get::<_, i64>(0)
        })
        .optional()
        .map_err(|_| DB)?
        .unwrap_or(0);
    if expected != current {
        return Err(OLD);
    }
    let version = current.checked_add(1).ok_or(DB)?;
    tx.execute("INSERT INTO task VALUES(?1,?2,?3) ON CONFLICT(project) DO UPDATE SET version=excluded.version,snapshot=excluded.snapshot",params![key,version,snap.to_string()]).map_err(|_|DB)?;
    tx.execute(
        "INSERT INTO event(project,version,hits) VALUES(?1,?2,?3)",
        params![key, version, hits],
    )
    .map_err(|_| DB)?;
    Ok(())
}

fn latest(db: &Connection, key: &str) -> Result<(i64, Value)> {
    let row = db
        .query_row(
            "SELECT version,snapshot FROM task WHERE project=?1",
            [key],
            |r| Ok((r.get::<_, i64>(0)?, r.get::<_, String>(1)?)),
        )
        .optional()
        .map_err(|_| DB)?;
    match row {
        None => Ok((0, json!({"rows":[],"scanned":0,"limited":false}))),
        Some((version, s)) => Ok((version, serde_json::from_str(&s).map_err(|_| DB)?)),
    }
}

pub fn run(ws: &Workspace, base: &Path, cmd: &Value, cancel: &AtomicBool) -> Result<Value> {
    controlled(ws, base, cmd, cancel, &AtomicBool::new(false))
}

pub fn controlled(
    ws: &Workspace,
    base: &Path,
    cmd: &Value,
    cancel: &AtomicBool,
    pause: &AtomicBool,
) -> Result<Value> {
    observed(ws, base, cmd, cancel, pause, &|_| {})
}
pub fn observed(
    ws: &Workspace,
    base: &Path,
    cmd: &Value,
    cancel: &AtomicBool,
    pause: &AtomicBool,
    notify: &dyn Fn(Value),
) -> Result<Value> {
    let key = cmd["projectKey"].as_str().ok_or(ROOT)?;
    check(ws, key, cancel)?;
    if !crate::decision::executable(&crate::decision::SEARCH, "project.read") {
        return Err("Yerel araştırma yeteneği doğrulanmadı.");
    }
    let mut db = connect(base)?;
    let (version, mut snap, progress) =
        progress::execute(&mut db, ws, key, cmd, cancel, pause, notify)?;
    let rows = snap["rows"]
        .as_array_mut()
        .filter(|r| r.len() <= LIMIT)
        .ok_or(DB)?;
    for row in rows {
        let path = row["path"].as_str().ok_or(DB)?;
        let line = row["line"]
            .as_u64()
            .and_then(|v| v.checked_sub(1))
            .ok_or(DB)?;
        let (status, excerpt) = match ws.read_for_review(path) {
            Ok(content) if row["sha256"] == digest(content.as_bytes()) => {
                let text = content.lines().nth(line as usize).ok_or(DB)?;
                let offset = row["offset"].as_u64().ok_or(DB)? as usize;
                let folded = fold(text);
                (
                    "current",
                    matched_excerpt(text, folded.get(..offset).ok_or(DB)?, 400),
                )
            }
            Ok(_) => ("changed", String::new()),
            Err("missing") => ("missing", String::new()),
            Err(_) => ("blocked", String::new()),
        };
        row["status"] = json!(status);
        row["excerpt"] = json!(excerpt);
    }
    // A late cancellation cannot undo a committed transaction.
    if ws.project_key()? != key {
        return Err(ROOT);
    }
    if progress["state"] == "completed" && snap["kind"].is_string() {
        snap["outputs"] = crate::delivery::outputs(&snap)?;
    } else {
        snap["outputs"] = json!([]);
    }
    snap["progress"] = progress;
    snap["recommendation"] = json!(crate::decision::local().reason);
    snap["codexInstalled"] =
        json!(crate::decision::registry()[1].health == crate::decision::Health::Installed);
    snap["agyAvailable"] =
        json!(crate::decision::registry()[2].health != crate::decision::Health::Unavailable);
    snap["version"] = json!(version);
    snap["project"] = json!(ws.label());
    snap["projectKey"] = json!(key);
    Ok(snap)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        process::Command,
        sync::{Arc, Barrier},
    };
    use tempfile::tempdir;
    fn project(base: &Path, name: &str) -> Workspace {
        let dir = base.join(name);
        fs::create_dir(&dir).unwrap();
        fs::write(dir.join("same.md"), format!("intro\n{name} marker")).unwrap();
        Workspace::new(&dir).unwrap()
    }
    fn request(ws: &Workspace, base: &Path, version: Option<i64>) -> Result<Value> {
        let rev = progress::revision(&connect(base).unwrap(), &ws.project_key()?)?;
        let cmd = json!({"revision":rev,"action":if version.is_some(){"scan"}else{"load"},"projectKey":ws.project_key()?,"version":version,"query":"marker"});
        run(ws, base, &cmd, &AtomicBool::new(false))
    }
    #[test]
    fn long_line_and_oversized_file_survive_reopen() {
        let tmp = tempdir().unwrap();
        let base = tmp.path();
        let ws = project(base, "Long");
        fs::write(ws.0.join("same.md"), format!("{} marker", "İ".repeat(800))).unwrap();
        fs::write(ws.0.join("large.txt"), vec![b'a'; MAX as usize + 1]).unwrap();
        request(&ws, base, Some(0)).unwrap();
        let result = request(&ws, base, None).unwrap();
        assert_eq!(result["limited"], true);
        assert_eq!(result["scanned"], 1);
        assert!(
            result["rows"][0]["excerpt"]
                .as_str()
                .unwrap()
                .contains("marker")
        );
    }
    #[test]
    fn project_isolation_and_invalidation() {
        let tmp = tempdir().unwrap();
        let base = tmp.path();
        let a = project(base, "Alpha");
        let b = project(base, "Beta");
        for ws in [&a, &b] {
            let snap = request(ws, base, Some(0)).unwrap();
            assert_eq!(snap["rows"][0]["line"], 2);
            assert_eq!(snap["rows"][0]["status"], "current");
            assert_eq!(
                snap["rows"][0]["sha256"],
                digest(ws.read("same.md").unwrap().as_bytes())
            );
        }
        assert_eq!(
            request(&b, base, None).unwrap()["rows"][0]["excerpt"],
            "Beta marker"
        );
        fs::write(a.0.join("same.md"), "replacement").unwrap();
        let changed = request(&a, base, None).unwrap();
        assert_eq!(changed["rows"][0]["status"], "changed");
        assert_eq!(changed["rows"][0]["excerpt"], "");
        fs::rename(a.0.join("same.md"), a.0.join("other.md")).unwrap();
        assert_eq!(
            request(&a, base, None).unwrap()["rows"][0]["status"],
            "missing"
        );
        let old = a.project_key().unwrap();
        let moved = base.join("Moved");
        fs::rename(&a.0, &moved).unwrap();
        let new = Workspace::new(&moved).unwrap();
        assert_eq!(request(&new, base, None).unwrap()["version"], 0);
        assert_eq!(
            run(
                &new,
                base,
                &json!({"action":"load","projectKey":old}),
                &AtomicBool::new(false)
            ),
            Err(ROOT)
        );
        assert_eq!(
            request(&b, base, None).unwrap()["rows"][0]["status"],
            "current"
        );
    }
    #[test]
    fn cancellation_limits_and_no_text_in_storage() {
        let tmp = tempdir().unwrap();
        let base = tmp.path();
        let ws = project(base, "Example");
        fs::write(
            ws.0.join("same.md"),
            "marker SENTINEL_PRIVATE_489\n".repeat(25),
        )
        .unwrap();
        let snap = request(&ws, base, Some(0)).unwrap();
        assert_eq!(snap["limited"], true);
        assert_eq!(snap["rows"].as_array().unwrap().len(), LIMIT);
        let flag = AtomicBool::new(true);
        let key = ws.project_key().unwrap();
        assert_eq!(
            run(
                &ws,
                base,
                &json!({"action":"scan","version":1,"projectKey":key,"query":"marker"}),
                &flag
            ),
            Err(STOP)
        );
        let mut db = connect(base).unwrap();
        let (_, saved) = latest(&db, &key).unwrap();
        assert!(!saved.to_string().contains("excerpt"));
        assert_eq!(commit(&mut db, &key, 1, &saved, || Err(STOP)), Err(STOP));
        assert_eq!(latest(&db, &key).unwrap().0, 1);
        drop(db);
        let bytes = fs::read(base.join("EminHub/Research/tasks.sqlite3")).unwrap();
        for s in ["SENTINEL_PRIVATE_489", "marker"] {
            assert!(!bytes.windows(s.len()).any(|b| b == s.as_bytes()))
        }
        fs::write(ws.0.join("same.md"), [255u8]).unwrap();
        let invalid = request(&ws, base, Some(1)).unwrap();
        assert_eq!(invalid["limited"], true);
        assert_eq!(invalid["rows"], json!([]));
    }
    #[test]
    fn simultaneous_writers_only_one_commits() {
        let tmp = tempdir().unwrap();
        let base = tmp.path();
        let ws = project(base, "Demo");
        request(&ws, base, Some(0)).unwrap();
        let barrier = Arc::new(Barrier::new(2));
        let results = std::thread::scope(|scope| {
            let workers: Vec<_> = (0..2)
                .map(|_| {
                    let b = barrier.clone();
                    let w = &ws;
                    scope.spawn(move || {
                        b.wait();
                        request(w, base, Some(1))
                    })
                })
                .collect();
            workers
                .into_iter()
                .map(|w| w.join().unwrap())
                .collect::<Vec<_>>()
        });
        assert_eq!(results.iter().filter(|r| r.is_ok()).count(), 1);
        assert!(results.contains(&Err(OLD)), "{results:?}");
        assert_eq!(request(&ws, base, None).unwrap()["version"], 2);
    }
    #[test]
    fn interrupted_writer_recovers() {
        // Exit the child without unwinding SQLite handles, on either side of COMMIT.
        if let Some(root) = std::env::var_os("EH_TASK_CRASH_FIXTURE") {
            let base = Path::new(&root);
            let mut db = connect(base).unwrap();
            let (v, snap) = latest(&db, "fixture").unwrap();
            commit(&mut db, "fixture", v, &snap, || {
                if std::env::var("EH_TASK_PHASE").unwrap() == "before" {
                    std::process::exit(71)
                }
                Ok(())
            })
            .unwrap();
            std::process::exit(72);
        }
        let tmp = tempdir().unwrap();
        let base = tmp.path();
        let snap = json!({"rows":[{"path":"one.md","line":2}]});
        let mut expected =
            commit(&mut connect(base).unwrap(), "fixture", 0, &snap, || Ok(())).unwrap();
        for i in 0..10 {
            let before = i % 2 == 0;
            let result = Command::new(std::env::current_exe().unwrap())
                .args([
                    "--exact",
                    "research_task::tests::interrupted_writer_recovers",
                ])
                .env("EH_TASK_CRASH_FIXTURE", base)
                .env("EH_TASK_PHASE", if before { "before" } else { "after" })
                .stdout(std::process::Stdio::null())
                .status()
                .unwrap();
            assert_eq!(result.code(), Some(if before { 71 } else { 72 }));
            if !before {
                expected += 1
            }
            let db = connect(base).unwrap();
            assert_eq!(latest(&db, "fixture").unwrap(), (expected, snap.clone()));
            let count: i64 = db
                .query_row(
                    "SELECT count(*) FROM event WHERE project='fixture' AND hits=1",
                    [],
                    |r| r.get(0),
                )
                .unwrap();
            assert_eq!(count, expected);
        }
    }
}
