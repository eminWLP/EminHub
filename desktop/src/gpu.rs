use crate::Result;
use rusqlite::{Connection, params};
use serde_json::{Value, json};
use std::{
    fs::{self, File},
    os::windows::process::CommandExt,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, Instant},
};
const BAD: &str = "GPU ölçümü alınamadı.";
const DB: &str = "Yerel işlem sırası açılamadı.";
const QUEUE_LIMIT: Duration = Duration::from_secs(250);
const CANCELLED: &str = "Sırada bekleyen işlem iptal edildi.";
const TIMEOUT: &str = "Sırada bekleme süresi doldu. Önceki işlem bitince tekrar dene.";

enum QueueError {
    Cancelled,
    Timeout,
    Lock,
}

fn wait_for_worker(
    dir: &Path,
    cancel: &AtomicBool,
    limit: Duration,
    mut progress: impl FnMut(Option<u128>),
) -> std::result::Result<File, QueueError> {
    let guard = File::options()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(dir.join("worker.lock"))
        .map_err(|_| QueueError::Lock)?;
    let start = Instant::now();
    let mut waiting = false;
    loop {
        if cancel.load(Ordering::Relaxed) {
            return Err(QueueError::Cancelled);
        }
        if start.elapsed() >= limit {
            return Err(QueueError::Timeout);
        }
        match guard.try_lock() {
            Ok(()) => {
                progress(Some(start.elapsed().as_millis()));
                return Ok(guard);
            }
            Err(std::fs::TryLockError::WouldBlock) => {
                if !waiting {
                    waiting = true;
                    progress(None);
                }
                std::thread::sleep(
                    Duration::from_millis(80).min(limit.saturating_sub(start.elapsed())),
                );
            }
            Err(_) => return Err(QueueError::Lock),
        }
    }
}
fn decode(line: &str) -> Result<Value> {
    let parts = line.trim().split(',').map(str::trim).collect::<Vec<_>>();
    if parts.len() != 4 || parts[0].is_empty() {
        return Err(BAD);
    }
    let parse = |i: usize| parts[i].parse::<u64>().map_err(|_| BAD);
    let (total, free, load) = (parse(1)?, parse(2)?, parse(3)?);
    if total == 0 || free > total || load > 100 {
        return Err(BAD);
    }
    Ok(json!({"name":parts[0],"total":total,"free":free,"load":load,"used":total-free}))
}
pub fn monitor() -> Result<Value> {
    let exe =
        PathBuf::from(std::env::var_os("SystemRoot").ok_or(BAD)?).join("System32/nvidia-smi.exe");
    let mut p = Command::new(exe)
        .creation_flags(0x08000000)
        .args([
            "--query-gpu=name,memory.total,memory.free,utilization.gpu",
            "--format=csv,noheader,nounits",
            "-i",
            "0",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| BAD)?;
    let start = Instant::now();
    while p.try_wait().map_err(|_| BAD)?.is_none() {
        if start.elapsed() > Duration::from_secs(4) {
            let _ = p.kill();
            let _ = p.wait();
            return Err(BAD);
        }
        std::thread::sleep(Duration::from_millis(30))
    }
    let out = p.wait_with_output().map_err(|_| BAD)?;
    if !out.status.success() {
        return Err(BAD);
    }
    decode(std::str::from_utf8(&out.stdout).map_err(|_| BAD)?)
}
fn room(free: Option<u64>, size: Option<u64>, resident: bool) -> bool {
    match (free, size) {
        (Some(f), Some(s)) if s > 0 => {
            f >= if resident {
                384
            } else {
                s.div_ceil(1048576).saturating_add(768)
            }
        }
        _ => false,
    }
}
fn root() -> Result<PathBuf> {
    Ok(PathBuf::from(std::env::var_os("LOCALAPPDATA").ok_or(DB)?).join("EminHub/Compute"))
}
pub struct Slot {
    db: Connection,
    _guard: File,
    id: i64,
    finished: bool,
    pub cpu: bool,
}
impl Slot {
    pub fn enter(
        kind: &str,
        size: Option<u64>,
        resident: bool,
        cancel: &AtomicBool,
    ) -> Result<Self> {
        Self::enter_with_progress(kind, size, || resident, cancel, |_| {})
    }
    pub(crate) fn enter_with_progress(
        kind: &str,
        size: Option<u64>,
        resident: impl FnOnce() -> bool,
        cancel: &AtomicBool,
        progress: impl FnMut(Option<u128>),
    ) -> Result<Self> {
        let dir = root()?;
        Self::acquire(&dir, kind, cancel, QUEUE_LIMIT, progress, || {
            // Another generation can load or evict the model while we wait.
            let resident = resident();
            if cancel.load(Ordering::Relaxed) {
                return false;
            }
            room(
                monitor().ok().and_then(|v| v["free"].as_u64()),
                size,
                resident,
            )
        })
    }
    fn acquire(
        dir: &Path,
        kind: &str,
        cancel: &AtomicBool,
        limit: Duration,
        progress: impl FnMut(Option<u128>),
        measure: impl FnOnce() -> bool,
    ) -> Result<Self> {
        fs::create_dir_all(dir).map_err(|_| DB)?;
        let db = Connection::open(dir.join("jobs.sqlite3")).map_err(|_| DB)?;
        db.busy_timeout(Duration::from_secs(3)).map_err(|_| DB)?;
        db.execute_batch("CREATE TABLE IF NOT EXISTS gpu_tasks(job_id INTEGER PRIMARY KEY,module_id TEXT,workload_profile TEXT,state TEXT,owner_pid INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP,started_at TEXT,finished_at TEXT,error_code TEXT,cancellation_reason TEXT);").map_err(|_|DB)?;
        db.execute("INSERT INTO gpu_tasks(module_id,workload_profile,state,owner_pid) VALUES('studio',?,'submitted',?)",params![kind,std::process::id()]).map_err(|_|DB)?;
        let id = db.last_insert_rowid();
        db.execute("UPDATE gpu_tasks SET state='queued' WHERE job_id=?", [id])
            .map_err(|_| DB)?;
        let guard = match wait_for_worker(dir, cancel, limit, progress) {
            Ok(guard) => guard,
            Err(error) => {
                let (state, reason, code, message) = match error {
                    QueueError::Cancelled => ("cancelled", Some("queue"), None, CANCELLED),
                    QueueError::Timeout => ("failed", None, Some("queue_timeout"), TIMEOUT),
                    QueueError::Lock => ("failed", None, Some("worker_lock"), DB),
                };
                db.execute(
                    "UPDATE gpu_tasks SET state=?,finished_at=CURRENT_TIMESTAMP,cancellation_reason=?,error_code=? WHERE job_id=?",
                    params![state, reason, code, id],
                ).map_err(|_| DB)?;
                return Err(message);
            }
        };
        let unfinished=db.execute("UPDATE gpu_tasks SET state='interrupted',finished_at=CURRENT_TIMESTAMP WHERE state IN ('granted','running')",[]).map_err(|_|DB)?;
        let cpu = unfinished != 0 || cancel.load(Ordering::Relaxed) || !measure();
        if cancel.load(Ordering::Relaxed) {
            db.execute(
                "UPDATE gpu_tasks SET state='cancelled',finished_at=CURRENT_TIMESTAMP,
                 cancellation_reason='device_selection' WHERE job_id=?",
                [id],
            )
            .map_err(|_| DB)?;
            return Err("Cihaz seçimi sırasında işlem iptal edildi.");
        }
        db.execute(
            "UPDATE gpu_tasks SET state='granted',workload_profile=? WHERE job_id=?",
            params![format!("{kind}/{}", if cpu { "cpu" } else { "gpu" }), id],
        )
        .map_err(|_| DB)?;
        db.execute(
            "UPDATE gpu_tasks SET state='running',started_at=CURRENT_TIMESTAMP WHERE job_id=?",
            [id],
        )
        .map_err(|_| DB)?;
        Ok(Self {
            db,
            _guard: guard,
            id,
            finished: false,
            cpu,
        })
    }
    pub fn finish(&mut self, ok: bool, cancelled: bool) -> Result<()> {
        let state = if cancelled {
            "cancelled"
        } else if ok {
            "completed"
        } else {
            "failed"
        };
        self.db
            .execute(
                "UPDATE gpu_tasks SET state=?,finished_at=CURRENT_TIMESTAMP WHERE job_id=?",
                params![state, self.id],
            )
            .map_err(|_| DB)?;
        self.finished = true;
        Ok(())
    }
}
impl Drop for Slot {
    fn drop(&mut self) {
        if !self.finished {
            let _ = self.finish(false, false);
        }
    }
}
#[test]
fn uncertain_or_small_gpu_uses_cpu() {
    assert!(!room(None, Some(100), false));
    assert!(!room(Some(400), None, false));
    assert!(!room(Some(700), Some(4096), false));
    assert!(room(Some(4096), Some(1048576), false));
    assert!(decode("RTX, 8000, 9100, 90").is_err());
}
#[test]
fn cancelled_device_selection_releases_worker_before_start() {
    let d = tempfile::tempdir().unwrap();
    let stop = AtomicBool::new(false);
    let result = Slot::acquire(
        d.path(),
        "chat",
        &stop,
        QUEUE_LIMIT,
        |_| {},
        || {
            stop.store(true, Ordering::Relaxed);
            true
        },
    );
    assert!(result.is_err());
    let mut retry = Slot::acquire(
        d.path(),
        "retry",
        &false.into(),
        Duration::from_secs(1),
        |_| {},
        || true,
    )
    .unwrap();
    assert!(!retry.cpu);
    let count: i64 = retry.db.query_row(
        "SELECT count(*) FROM gpu_tasks WHERE state='cancelled' AND cancellation_reason='device_selection'
         AND started_at IS NULL AND finished_at IS NOT NULL",
        [], |row| row.get(0),
    ).unwrap();
    assert_eq!(count, 1);
    retry.finish(true, false).unwrap();
}
#[test]
fn timeout_leaves_owner_running_and_allows_retry() {
    let d = tempfile::tempdir().unwrap();
    let mut owner = Slot::acquire(
        d.path(),
        "owner",
        &false.into(),
        QUEUE_LIMIT,
        |_| {},
        || true,
    )
    .unwrap();
    let mut events = vec![];
    let result = Slot::acquire(
        d.path(),
        "waiting",
        &false.into(),
        Duration::from_millis(40),
        |event| events.push(event),
        || panic!("timed out job reached device selection"),
    );
    assert_eq!(result.err(), Some(TIMEOUT));
    assert_eq!(events, [None]);
    let count: i64 = owner
        .db
        .query_row(
            "SELECT count(*) FROM gpu_tasks WHERE state='failed' AND error_code='queue_timeout'
         AND cancellation_reason IS NULL AND started_at IS NULL AND finished_at IS NOT NULL",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(count, 1);
    let state: String = owner
        .db
        .query_row(
            "SELECT state FROM gpu_tasks WHERE job_id=?",
            [owner.id],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(state, "running");
    owner.finish(true, false).unwrap();
    drop(owner);
    let mut retry = Slot::acquire(
        d.path(),
        "retry",
        &false.into(),
        QUEUE_LIMIT,
        |_| {},
        || true,
    )
    .unwrap();
    assert!(!retry.cpu);
    retry.finish(true, false).unwrap();
}
#[test]
fn lock_open_failure_does_not_leave_a_queued_job() {
    let d = tempfile::tempdir().unwrap();
    fs::create_dir(d.path().join("worker.lock")).unwrap();
    let result = Slot::acquire(
        d.path(),
        "chat",
        &false.into(),
        QUEUE_LIMIT,
        |_| panic!(),
        || panic!(),
    );
    assert_eq!(result.err(), Some(DB));
    let db = Connection::open(d.path().join("jobs.sqlite3")).unwrap();
    let count: i64 = db
        .query_row(
            "SELECT count(*) FROM gpu_tasks WHERE state='failed' AND error_code='worker_lock'
         AND started_at IS NULL AND finished_at IS NOT NULL",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(count, 1);
}
#[test]
fn cancelled_waiter_never_starts() {
    let d = tempfile::tempdir().unwrap();
    let mut owner = Slot::acquire(
        d.path(),
        "owner",
        &false.into(),
        QUEUE_LIMIT,
        |_| {},
        || true,
    )
    .unwrap();
    let stop = AtomicBool::new(false);
    let result = Slot::acquire(
        d.path(),
        "waiting",
        &stop,
        QUEUE_LIMIT,
        |event| {
            assert_eq!(event, None);
            stop.store(true, Ordering::Relaxed);
        },
        || panic!("cancelled job reached device selection"),
    );
    assert_eq!(result.err(), Some(CANCELLED));
    assert!(stop.load(Ordering::Relaxed));
    owner.finish(true, false).unwrap();
    drop(owner);
    let db = Connection::open(d.path().join("jobs.sqlite3")).unwrap();
    let count: i64 = db.query_row(
        "SELECT count(*) FROM gpu_tasks WHERE state='cancelled' AND cancellation_reason='queue' AND started_at IS NULL",
        [],
        |row| row.get(0),
    ).unwrap();
    assert_eq!(count, 1);
}
#[test]
fn serializes_workers() {
    let d = tempfile::tempdir().unwrap();
    let mut job = Slot::acquire(
        d.path(),
        "test",
        &false.into(),
        QUEUE_LIMIT,
        |_| {},
        || true,
    )
    .unwrap();
    let p = d.path().to_owned();
    let (tx, rx) = std::sync::mpsc::channel();
    let t = std::thread::spawn(move || {
        let mut job = Slot::acquire(
            &p,
            "other",
            &false.into(),
            QUEUE_LIMIT,
            |event| tx.send(event).unwrap(),
            || false,
        )
        .unwrap();
        assert!(job.cpu);
        job.finish(true, false).unwrap()
    });
    assert_eq!(rx.recv_timeout(Duration::from_secs(5)).unwrap(), None);
    assert!(!t.is_finished());
    job.finish(true, false).unwrap();
    drop(job);
    t.join().unwrap();
    assert!(rx.recv().unwrap().is_some());
    assert!(rx.try_recv().is_err());
    let db = Connection::open(d.path().join("jobs.sqlite3")).unwrap();
    assert_eq!(
        db.query_row(
            "SELECT count(*) FROM gpu_tasks WHERE state='completed'",
            [],
            |r| r.get::<_, i64>(0)
        )
        .unwrap(),
        2
    );
}
