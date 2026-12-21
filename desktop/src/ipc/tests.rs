#![cfg(test)]
use super::*;

fn saturated_state() -> (IpcState, mpsc::Sender<()>) {
    let mut workers = WorkQueues::new().expect("İşçiler açılamadı");
    workers.long = WorkerPool::new("test-full", 1, 1).expect("Test havuzu açılamadı");
    let (started_tx, started_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    assert!(
        workers
            .long
            .sender
            .send(Box::new(move || {
                let _ = started_tx.send(());
                let _ = release_rx.recv();
            }))
            .is_ok()
    );
    started_rx
        .recv_timeout(std::time::Duration::from_secs(5))
        .expect("İşçi başlamadı");
    assert!(workers.long.sender.try_send(Box::new(|| {})).is_ok());
    let (recovery_tx, _) = mpsc::sync_channel(1);
    (
        IpcState {
            config: AppConfig::from_args(),
            workers,
            launch: std::time::Instant::now(),
            cloud_busy: Arc::new(AtomicBool::new(false)),
            active: None,
            test_dir: None,
            task_base: None,
            active_task: None,
            tools: Arc::new(Mutex::new(tools::Tools::default())),
            recovery_tx,
            server: None,
        },
        release_tx,
    )
}

#[test]
fn full_chat_queue_preserves_active_job() {
    let (mut state, release) = saturated_state();
    let active = Arc::new(AtomicBool::new(false));
    state.active = Some(active.clone());
    let (tx, rx) = mpsc::channel();
    handle_chat(&mut state, json!({"cmd":"send","id":2}), move |v| {
        let _ = tx.send(v);
    });
    assert!(!active.load(Ordering::Relaxed));
    assert!(Arc::ptr_eq(
        state.active.as_ref().expect("Aktif iş yok"),
        &active
    ));
    assert_eq!(rx.recv().expect("Yanıt yok")["type"], "done");
    let _ = release.send(());
}

#[test]
fn superseded_queued_chat_still_gets_a_terminal_reply() {
    let (mut state, release_old) = saturated_state();
    let _ = release_old.send(());
    state.workers.long = WorkerPool::new("test-cancel", 1, 2).expect("Test havuzu açılamadı");
    let (started_tx, started_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    assert!(
        state
            .workers
            .long
            .sender
            .send(Box::new(move || {
                let _ = started_tx.send(());
                let _ = release_rx.recv();
            }))
            .is_ok()
    );
    started_rx
        .recv_timeout(std::time::Duration::from_secs(5))
        .expect("İşçi başlamadı");
    let (tx, rx) = mpsc::channel();
    for id in [1, 2] {
        let tx = tx.clone();
        handle_chat(&mut state, json!({"cmd":"send","id":id}), move |v| {
            let _ = tx.send(v);
        });
    }
    let _ = release_tx.send(());
    let first = rx
        .recv_timeout(std::time::Duration::from_secs(5))
        .expect("İlk yanıt yok");
    let second = rx
        .recv_timeout(std::time::Duration::from_secs(5))
        .expect("İkinci yanıt yok");
    assert_eq!(first["id"], 1);
    assert_eq!(first["type"], "done");
    assert_eq!(first["code"], "cancelled");
    assert_eq!(second["id"], 2);
    assert_eq!(second["type"], "done");
    assert!(second["error"].is_string());
}

#[test]
fn full_research_queue_preserves_active_task() {
    let (mut state, release) = saturated_state();
    let cancel = Arc::new(AtomicBool::new(false));
    let pause = Arc::new(AtomicBool::new(false));
    state.active_task = Some((1, cancel.clone(), pause.clone()));
    let (tx, rx) = mpsc::channel();
    handle_research_task(&mut state, json!({"cmd":"researchTask","id":2}), move |v| {
        let _ = tx.send(v);
    });
    assert_eq!(state.active_task.as_ref().map(|t| t.0), Some(1));
    assert!(!cancel.load(Ordering::Relaxed) && !pause.load(Ordering::Relaxed));
    assert_eq!(rx.recv().expect("Yanıt yok")["type"], "researchTask");
    let _ = release.send(());
}

#[test]
fn full_queue_rejects_without_blocking() {
    let pool = WorkerPool::new("test", 1, 1).unwrap();
    let (started_tx, started_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    assert!(
        pool.sender
            .send(Box::new(move || {
                started_tx.send(()).unwrap();
                release_rx.recv().unwrap();
            }))
            .is_ok()
    );
    started_rx
        .recv_timeout(std::time::Duration::from_secs(5))
        .unwrap();
    assert!(pool.sender.try_send(Box::new(|| {})).is_ok());
    let (reply_tx, reply_rx) = mpsc::channel();
    let accepted = enqueue(
        &pool,
        move |v| {
            let _ = reply_tx.send(v);
        },
        json!({"type":"busy"}),
        |_| {},
    );
    assert!(!accepted);
    assert_eq!(reply_rx.recv().unwrap()["type"], "busy");
    release_tx.send(()).unwrap();
}

#[test]
fn panic_replies_with_job_id_and_worker_continues() {
    let pool = WorkerPool::new("test-panic", 1, 2).unwrap();
    let (tx, rx) = mpsc::channel();
    let first = tx.clone();
    assert!(enqueue(
        &pool,
        move |v| {
            let _ = first.send(v);
        },
        busy_reply(&json!({"cmd":"send","id":42})),
        |_| panic!("test job")
    ));
    assert!(enqueue(
        &pool,
        move |v| {
            let _ = tx.send(v);
        },
        json!({"type":"busy"}),
        |emit| emit(json!({"type":"next"}))
    ));
    let reply = rx.recv_timeout(std::time::Duration::from_secs(5)).unwrap();
    assert_eq!(reply["type"], "done");
    assert_eq!(reply["id"], 42);
    assert!(reply["error"].is_string());
    assert_eq!(
        rx.recv_timeout(std::time::Duration::from_secs(5)).unwrap()["type"],
        "next"
    );
}
