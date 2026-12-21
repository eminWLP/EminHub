use crate::{AppConfig, Ui, chat_archive, files, free_ai, project_draft, recovery, tools};
use eminhub_desktop::{board, model};
use serde_json::{Value, json};
use std::{
    path::PathBuf,
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, Ordering},
        mpsc,
    },
    thread,
};
use tao::{event_loop::ControlFlow, window::Window};

type Job = Box<dyn FnOnce() + Send + 'static>;

struct WorkerPool {
    sender: mpsc::SyncSender<Job>,
}

impl WorkerPool {
    fn new(name: &str, workers: usize, capacity: usize) -> std::io::Result<Self> {
        let (sender, receiver) = mpsc::sync_channel::<Job>(capacity);
        let receiver = Arc::new(Mutex::new(receiver));
        for index in 0..workers {
            let receiver = receiver.clone();
            thread::Builder::new()
                .name(format!("{name}-{index}"))
                .spawn(move || {
                    loop {
                        // Release the receiver lock before executing the job.
                        let job = receiver.lock().ok().and_then(|rx| rx.recv().ok());
                        let Some(job) = job else { break };
                        if std::panic::catch_unwind(std::panic::AssertUnwindSafe(job)).is_err() {
                            eprintln!("IPC işçisi beklenmeyen bir hatayla karşılaştı.");
                        }
                    }
                })?;
        }
        Ok(Self { sender })
    }
}

pub(crate) struct WorkQueues {
    normal: WorkerPool,
    long: WorkerPool,
}

impl WorkQueues {
    pub(crate) fn new() -> std::io::Result<Self> {
        Ok(Self {
            normal: WorkerPool::new("studio-ipc", 4, 32)?,
            long: WorkerPool::new("studio-model", 2, 8)?,
        })
    }
}

fn enqueue<F>(
    pool: &WorkerPool,
    emit: F,
    failure: Value,
    work: impl FnOnce(F) + Send + 'static,
) -> bool
where
    F: Fn(Value) + Send + Clone + 'static,
{
    let fallback = emit.clone();
    let mut panicked = failure.clone();
    panicked["error"] = json!("İş beklenmeyen bir hatayla durdu. Yeniden dene.");
    panicked["message"] = panicked["error"].clone();
    let on_panic = emit.clone();
    if pool
        .sender
        .try_send(Box::new(move || {
            if std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| work(emit))).is_err() {
                on_panic(panicked);
            }
        }))
        .is_err()
    {
        fallback(failure);
        false
    } else {
        true
    }
}

pub(crate) fn busy_reply(cmd: &Value) -> Value {
    let kind = match cmd["cmd"].as_str().unwrap_or_default() {
        "send" => "done",
        "researchTask" => "researchTask",
        "deliver" => "delivery",
        "freeAI" => "freeAI",
        "board" => "board",
        "tool" => "tool",
        "models" | "start" => "models",
        "hardware" => "hardware",
        "remember" | "resume" => "recovery",
        _ => "error",
    };
    json!({"type":kind,"cmd":cmd["cmd"],"ticket":cmd["ticket"],"error":"İş kuyruğu dolu. Biraz sonra yeniden dene.",
        "id":cmd["id"],"action":cmd["action"],"job":cmd["job"],"name":cmd["name"],
        "ok":false,"message":"İş kuyruğu dolu. Biraz sonra yeniden dene."})
}

pub(crate) struct IpcState {
    pub config: AppConfig,
    pub workers: WorkQueues,
    pub launch: std::time::Instant,
    pub cloud_busy: Arc<AtomicBool>,
    pub active: Option<Arc<AtomicBool>>,
    pub test_dir: Option<tempfile::TempDir>,
    pub task_base: Option<PathBuf>,
    pub active_task: Option<(u64, Arc<AtomicBool>, Arc<AtomicBool>)>,
    pub tools: Arc<Mutex<tools::Tools>>,
    pub recovery_tx: mpsc::SyncSender<Value>,
    pub server: Option<std::process::Child>,
}

pub(crate) fn start_local() -> std::io::Result<std::process::Child> {
    use std::os::windows::process::CommandExt;
    let dir = std::env::var_os("LOCALAPPDATA").ok_or(std::io::ErrorKind::NotFound)?;
    std::process::Command::new(PathBuf::from(dir).join("Programs/Ollama/ollama.exe"))
        .arg("serve")
        .env(
            "OLLAMA_HOST",
            model::local_address().map_err(std::io::Error::other)?,
        )
        .env("OLLAMA_NO_CLOUD", "1")
        .env("OLLAMA_CONTEXT_LENGTH", "4096")
        .creation_flags(0x08000000)
        .spawn()
}

pub(crate) fn spawn_recovery(
    tools: Arc<Mutex<tools::Tools>>,
    reply: tao::event_loop::EventLoopProxy<Ui>,
) -> mpsc::SyncSender<Value> {
    let (recovery_tx, recovery_rx) = mpsc::sync_channel::<Value>(32);
    thread::spawn(move || {
        for mut command in recovery_rx {
            let result = recovery::home().and_then(|root| {
                if command["cmd"] == "remember" && command["resetRecovery"] == true {
                    recovery::confirm_reset(&root)?;
                    return Ok(Value::Null);
                }
                let mut locked = tools.lock().map_err(|_| "Kasa kilitli.")?;
                if command["cmd"] == "remember" {
                    command["project"] = if command["rememberProject"] == true {
                        locked.bookmark().unwrap_or(Value::Null)
                    } else {
                        Value::Null
                    };
                }
                let mut data = recovery::handle(&root, &command, &mut locked.vault)?;
                if command["cmd"] == "resume" && data["rememberProject"] == true {
                    match locked.resume_project(&data["project"]) {
                        Ok(project) => data["project"] = project,
                        Err(error) => {
                            data["project"] = Value::Null;
                            data["projectWarning"] = json!(error);
                        }
                    }
                }
                Ok(data)
            });
            let mut value = match result {
                Ok(x) => json!({"type":"recovery","value":x,"cmd":command["cmd"]}),
                Err(error) => json!({"type":"recovery","error":error,"cmd":command["cmd"]}),
            };
            value["ticket"] = command["ticket"].clone();
            value["resetRecovery"] = command["resetRecovery"].clone();
            let _ = reply.send_event(Ui::Reply(value));
        }
    });
    recovery_tx
}

// Classify commands on the parsing worker. Window and state effects remain on the UI thread.
pub(crate) fn route(cmd: &Value) -> Option<&'static str> {
    const COMMANDS: &[&str] = &[
        "freeAI",
        "board",
        "resume",
        "remember",
        "taskFixture",
        "taskPause",
        "taskCancel",
        "deliver",
        "researchTask",
        "tool",
        "theme",
        "hardware",
        "checked",
        "exit",
        "models",
        "start",
        "stop",
        "send",
        "save",
        "saveCode",
        "export",
        "open",
        "attach",
        "saveChats",
        "loadChats",
    ];
    let name = cmd["cmd"].as_str()?;
    COMMANDS.iter().copied().find(|entry| *entry == name)
}

pub(crate) fn dispatch(
    state: &mut IpcState,
    window: &Window,
    control: &mut ControlFlow,
    cmd: Value,
    route: &'static str,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
    match route {
        "freeAI" => handle_cloud(state, cmd, emit),
        "board" => handle_board(state, cmd, emit),
        "resume" | "remember" if !state.config.test => {
            if let Err(error) = state.recovery_tx.try_send(cmd) {
                let cmd = match error {
                    mpsc::TrySendError::Full(cmd) | mpsc::TrySendError::Disconnected(cmd) => cmd,
                };
                emit(
                    json!({"type":"recovery","cmd":cmd["cmd"],"ticket":cmd["ticket"],
                    "error":"Kurtarma kuyruğu dolu. Yeniden dene."}),
                );
            }
        }
        "taskFixture" if state.config.test && state.config.tasks_enabled => {
            handle_fixture(state, emit)
        }
        "taskPause" | "taskCancel" if state.config.tasks_enabled => {
            if let Some((id, cancel, pause)) = &state.active_task
                && Some(*id) == cmd["id"].as_u64()
            {
                if cmd["cmd"] == "taskPause" {
                    pause
                } else {
                    cancel
                }
                .store(true, Ordering::Release);
            }
        }
        "deliver" if state.config.tasks_enabled => handle_deliver(state, cmd, emit),
        "researchTask" if state.config.tasks_enabled => handle_research_task(state, cmd, emit),
        "tool" => handle_tool(state, cmd, emit),
        "theme" => window.set_theme(Some(if cmd["dark"] == true {
            tao::window::Theme::Dark
        } else {
            tao::window::Theme::Light
        })),
        "hardware" => {
            enqueue(&state.workers.normal, emit, busy_reply(&cmd), move |emit| {
                emit(json!({"type":"hardware","gpu":eminhub_desktop::gpu::monitor().ok()}));
            });
        }
        "checked" if state.config.test => {
            if state.config.live || state.config.timings {
                use std::io::Write;
                let _ = writeln!(std::io::stdout(), "Studio timings: {}", cmd["timings"]);
            }
            drop(state.test_dir.take());
            std::process::exit(if cmd["ok"] == true { 0 } else { 2 });
        }
        "exit" => {
            if let Some(mut child) = state.server.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
            *control = ControlFlow::Exit;
        }
        "models" | "start" => handle_models(state, cmd, emit),
        "stop" => {
            if let Some(flag) = state.active.take() {
                flag.store(true, Ordering::Relaxed);
            }
        }
        "send" => handle_chat(state, cmd, emit),
        "save" | "saveCode" | "export" | "open" | "attach" | "saveChats" | "loadChats" => {
            let handler = match cmd["cmd"].as_str() {
                Some("saveChats" | "loadChats") => chat_archive::handle,
                _ => files::handle,
            };
            enqueue(&state.workers.normal, emit, busy_reply(&cmd), move |emit| {
                emit(handler(&cmd).unwrap_or_else(|e| json!({"type":"error","error":e})));
            });
        }
        _ => {}
    }
}

fn handle_cloud(state: &IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    if state.config.test {
        emit(json!({"type":"freeAI","error":"Deneme · ağ kapalı"}));
        return;
    }
    if state.cloud_busy.swap(true, Ordering::AcqRel) {
        return;
    }
    let busy = state.cloud_busy.clone();
    if !enqueue(&state.workers.long, emit, busy_reply(&cmd), move |emit| {
        struct ClearBusy(Arc<AtomicBool>);
        impl Drop for ClearBusy {
            fn drop(&mut self) {
                self.0.store(false, Ordering::Release);
            }
        }
        let _clear_busy = ClearBusy(busy);
        let answer = free_ai::send(&cmd);
        emit(match answer {
            Ok(text) => json!({"type":"freeAI","value":text}),
            Err(error) => json!({"type":"freeAI","error":error}),
        });
    }) {
        state.cloud_busy.store(false, Ordering::Release);
    }
}

fn handle_board(state: &IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    let base = if state.config.test {
        state
            .test_dir
            .as_ref()
            .map(|dir| dir.path().to_owned())
            .ok_or("Test alanı yok.")
    } else {
        recovery::home()
    };
    enqueue(&state.workers.normal, emit, busy_reply(&cmd), move |emit| {
        let result = base.and_then(|root| {
            if cmd["action"] == "draft" {
                project_draft::handle(&root, &cmd)
            } else {
                board::handle(&root, &cmd)
            }
        });
        emit(match result {
            Ok(value) => json!({"type":"board","action":cmd["action"],"value":value}),
            Err(error) => json!({"type":"board","action":cmd["action"],"error":error}),
        });
    });
}

fn handle_fixture(state: &IpcState, emit: impl Fn(Value) + Send + Clone + 'static) {
    if let Some(dir) = &state.test_dir {
        let root = dir.path().join("Demo");
        let _ = std::fs::create_dir_all(&root);
        let _ = std::fs::write(root.join("sample.md"), "Başlık\nUmurlu");
        let _ = std::fs::write(root.join("first.md"), "satır\n".repeat(50000));
        let ws = eminhub_desktop::workspace::Workspace::new(&root)
            .expect("Test çalışma alanı oluşturulamadı");
        let info = state
            .tools
            .lock()
            .expect("Test araç kilidi açılamadı")
            .resume_project(&json!({"path":root,"key":ws.project_key().expect("Test proje anahtarı oluşturulamadı")}))
            .expect("Test projesi açılamadı");
        emit(json!({"type":"taskFixture","value":info}));
    }
}

fn handle_tool(state: &IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    let tools = state.tools.clone();
    enqueue(&state.workers.normal, emit, busy_reply(&cmd), move |emit| {
        let result = tools
            .lock()
            .map_err(|_| "Araç kilitli.")
            .and_then(|mut locked| locked.handle(&cmd));
        emit(match result {
            Ok(value) => json!({"type":"tool","value":value}),
            Err(e) => json!({"type":"tool","error":e}),
        });
    });
}

fn handle_chat(state: &mut IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    let flag = Arc::new(AtomicBool::new(false));
    let worker_flag = flag.clone();
    let accepted = enqueue(&state.workers.long, emit, busy_reply(&cmd), move |emit| {
        let id = &cmd["id"];
        let result = eminhub_desktop::chat::prompt(&cmd).and_then(|request| {
            model::ask_with_progress(
                &request,
                &worker_flag,
                |text| emit(json!({"type":"chunk","id":id,"text":text})),
                |ms| emit(json!({"type":"queue","id":id,"wait_ms":ms})),
            )
        });
        if !worker_flag.load(Ordering::Relaxed) {
            emit(json!({"type":"done","id":id,"error":result.err()}));
        }
    });
    if accepted && let Some(old) = state.active.replace(flag) {
        old.store(true, Ordering::Relaxed);
    }
}

fn handle_deliver(state: &IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    let fixture_target = state.test_dir.as_ref().map(|d| d.path().to_path_buf());
    let tools = state.tools.clone();
    let base = state.task_base.clone();
    let test = state.config.test;
    enqueue(&state.workers.normal, emit, busy_reply(&cmd), move |emit| {
        let save = || -> eminhub_desktop::Result<()> {
            let id = cmd["job"]
                .as_str()
                .filter(|s| s.len() == 32)
                .ok_or("Görev seç.")?;
            let name = cmd["name"].as_str().ok_or("Dosya seç.")?;
            let dir = if test {
                let parent = fixture_target.as_ref().ok_or("Test dizini yok.")?;
                let folder = parent.join("outputs");
                std::fs::create_dir_all(&folder).map_err(|_| "Test dizini açılamadı.")?;
                folder
            } else {
                rfd::FileDialog::new()
                    .set_title("Yeni dosya için hedef klasör seç")
                    .pick_folder()
                    .ok_or("Kaydetme iptal edildi.")?
            };
            let guard = tools.lock().map_err(|_| "Proje kilitli.")?;
            let ws = guard.task_workspace(&cmd["projectKey"])?;
            let value = eminhub_desktop::research_task::run(
                &ws,
                base.as_deref().ok_or("Dizin yok.")?,
                &json!({"action":"load","projectKey":cmd["projectKey"],"job":id}),
                &AtomicBool::new(false),
            )?;
            let outputs = value["outputs"]
                .as_array()
                .filter(|v| !v.is_empty())
                .ok_or("Kaynak değişti veya görev tamamlanmadı.")?;
            if name == "orbit.webm" && matches!(value["kind"].as_str(), Some("movie" | "channel")) {
                let data = cmd["clip"]
                    .as_array()
                    .filter(|a| a.len() <= 2_000_000)
                    .ok_or("Video boyutu geçersiz.")?;
                let bytes = data
                    .iter()
                    .map(|v| {
                        v.as_u64()
                            .and_then(|n| u8::try_from(n).ok())
                            .ok_or("Video verisi geçersiz.")
                    })
                    .collect::<eminhub_desktop::Result<Vec<_>>>()?;
                if !bytes.starts_with(&[26, 69, 223, 163])
                    || !bytes.windows(6).any(|s| s == b"A_OPUS")
                    || !bytes.windows(5).any(|s| s == b"V_VP8")
                {
                    return Err("WebM doğrulanamadı.");
                }
                return eminhub_desktop::delivery::save(&dir.join(name), name, &bytes);
            }
            let file = outputs
                .iter()
                .find(|v| v["name"] == name && v["hash"] == cmd["hash"])
                .ok_or("Önizleme değişti.")?;
            eminhub_desktop::delivery::save(
                &dir.join(name),
                name,
                file["text"].as_str().ok_or("İçerik yok.")?.as_bytes(),
            )
        };
        let result = save();
        emit(json!({
            "type": "delivery",
            "job": cmd["job"],
            "name": cmd["name"],
            "ok": result.is_ok(),
            "message": result.err().unwrap_or("Yeni dosya kaydedildi ve doğrulandı.")
        }));
    });
}

fn handle_research_task(
    state: &mut IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
    let Some(id) = cmd["id"].as_u64() else {
        return;
    };
    let cancel = Arc::new(AtomicBool::new(false));
    let pause = Arc::new(AtomicBool::new(false));
    let worker_cancel = cancel.clone();
    let worker_pause = pause.clone();
    let base = state.task_base.clone();
    let tools = state.tools.clone();
    let accepted = enqueue(&state.workers.long, emit, busy_reply(&cmd), move |emit| {
        let result = tools
            .lock()
            .map_err(|_| "Proje kilitli.")
            .and_then(|s| s.task_workspace(&cmd["projectKey"]));
        let result = result.and_then(|ws| {
            eminhub_desktop::research_task::observed(
                &ws,
                base.as_deref().ok_or("Yerel dizin bulunamadı.")?,
                &cmd,
                &worker_cancel,
                &worker_pause,
                &|progress| emit(json!({"type":"taskTick","id":id,"value":progress})),
            )
        });
        emit(match result {
            Ok(value) => json!({"type":"researchTask","id":id,"value":value}),
            Err(error) => json!({"type":"researchTask","id":id,"error":error}),
        });
    });
    if accepted && let Some((_, _, previous)) = state.active_task.replace((id, cancel, pause)) {
        previous.store(true, Ordering::Release);
    }
}

fn handle_models(state: &mut IpcState, cmd: Value, emit: impl Fn(Value) + Send + Clone + 'static) {
    if state.config.test && !state.config.live {
        emit(
            json!({"type":"models","names":[],"name":"","startup_ms":state.launch.elapsed().as_millis()}),
        );
        return;
    }
    let start = cmd["cmd"] == "start";
    if start
        && !state
            .server
            .as_mut()
            .is_some_and(|p| matches!(p.try_wait(), Ok(None)))
    {
        let approval = rfd::MessageDialog::new()
            .set_title("Yerel Ollama başlatma")
            .set_description("Studio yerel Ollama sunucusunu başlatsın mı?")
            .set_buttons(rfd::MessageButtons::YesNo)
            .show();
        if approval != rfd::MessageDialogResult::Yes {
            emit(json!({"type":"models","error":"Ollama başlatma onaylanmadı."}));
            return;
        }
        state.server = start_local().ok();
    }
    enqueue(&state.workers.long, emit, busy_reply(&cmd), move |emit| {
        let name = std::env::var("EMINHUB_NAME").unwrap_or_default();
        let name: String = name
            .split_whitespace()
            .take(2)
            .collect::<Vec<_>>()
            .join(" ")
            .chars()
            .take(22)
            .collect();
        let mut result = model::models();
        if start {
            for _ in 0..8 {
                if result.is_ok() {
                    break;
                }
                thread::sleep(std::time::Duration::from_millis(450));
                result = model::models();
            }
        }
        emit(match result {
            Ok(names) => json!({"type":"models","names":names,"name":name}),
            Err(e) => json!({"type":"models","error":e,"name":name}),
        });
    });
}

#[cfg(test)]
mod tests {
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
}
