#![cfg(test)]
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
    let mut expected = commit(&mut connect(base).unwrap(), "fixture", 0, &snap, || Ok(())).unwrap();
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
