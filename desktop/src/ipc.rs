use crate::{Ui, chat_archive, files, free_ai, project_draft, recovery, tools};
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

pub(crate) struct IpcState {
    pub test: bool,
    pub live: bool,
    pub tasks_enabled: bool,
    pub launch: std::time::Instant,
    pub cloud_busy: Arc<AtomicBool>,
    pub active: Option<Arc<AtomicBool>>,
    pub test_dir: Option<tempfile::TempDir>,
    pub task_base: Option<PathBuf>,
    pub active_task: Option<(u64, Arc<AtomicBool>, Arc<AtomicBool>)>,
    pub tools: Arc<Mutex<tools::Tools>>,
    pub recovery_tx: mpsc::Sender<Value>,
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
) -> mpsc::Sender<Value> {
    let (recovery_tx, recovery_rx) = mpsc::channel::<Value>();
    thread::spawn(move || {
        for mut command in recovery_rx {
            let result = recovery::home().and_then(|root| {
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
            let _ = reply.send_event(Ui::Reply(value));
        }
    });
    recovery_tx
}

pub(crate) fn dispatch(
    state: &mut IpcState,
    window: &Window,
    control: &mut ControlFlow,
    cmd: Value,
    emit: impl Fn(Value) + Send + 'static,
) {
    match cmd["cmd"].as_str().unwrap_or_default() {
        "freeAI" => {
            if state.test {
                emit(json!({"type":"freeAI","error":"Deneme · ağ kapalı"}));
                return;
            }
            if state.cloud_busy.swap(true, Ordering::AcqRel) {
                return;
            }
            let busy = state.cloud_busy.clone();
            thread::spawn(move || {
                let answer = free_ai::send(&cmd);
                busy.store(false, Ordering::Release);
                emit(match answer {
                    Ok(text) => json!({"type":"freeAI","value":text}),
                    Err(error) => json!({"type":"freeAI","error":error}),
                });
            });
        }
        "board" => {
            let base = if state.test {
                state
                    .test_dir
                    .as_ref()
                    .map(|dir| dir.path().to_owned())
                    .ok_or("Test alanı yok.")
            } else {
                recovery::home()
            };
            thread::spawn(move || {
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
        "resume" | "remember" if !state.test => {
            let _ = state.recovery_tx.send(cmd);
        }
        "taskFixture" if state.test && state.tasks_enabled => {
            if let Some(dir) = &state.test_dir {
                let root = dir.path().join("Demo");
                let _ = std::fs::create_dir_all(&root);
                let _ = std::fs::write(root.join("sample.md"), "Başlık\nUmurlu");
                let _ = std::fs::write(root.join("first.md"), "satır\n".repeat(50000));
                let ws = eminhub_desktop::workspace::Workspace::new(&root).unwrap();
                let info = state
                    .tools
                    .lock()
                    .unwrap()
                    .resume_project(&json!({"path":root,"key":ws.project_key().unwrap()}))
                    .unwrap();
                emit(json!({"type":"taskFixture","value":info}));
            }
        }
        "taskPause" | "taskCancel" if state.tasks_enabled => {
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
        "deliver" if state.tasks_enabled => handle_deliver(state, cmd, emit),
        "researchTask" if state.tasks_enabled => handle_research_task(state, cmd, emit),
        "tool" => {
            let tools = state.tools.clone();
            thread::spawn(move || {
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
        "theme" => window.set_theme(Some(if cmd["dark"] == true {
            tao::window::Theme::Dark
        } else {
            tao::window::Theme::Light
        })),
        "hardware" => {
            thread::spawn(move || {
                emit(json!({"type":"hardware","gpu":eminhub_desktop::gpu::monitor().ok()}));
            });
        }
        "checked" if state.test => {
            if state.live || std::env::args().any(|arg| arg == "--timings") {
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
        "send" => {
            let flag = Arc::new(AtomicBool::new(false));
            if let Some(old) = state.active.replace(flag.clone()) {
                old.store(true, Ordering::Relaxed);
            }
            thread::spawn(move || {
                let id = &cmd["id"];
                let result = eminhub_desktop::chat::prompt(&cmd).and_then(|request| {
                    model::ask_with_progress(
                        &request,
                        &flag,
                        |text| emit(json!({"type":"chunk","id":id,"text":text})),
                        |ms| emit(json!({"type":"queue","id":id,"wait_ms":ms})),
                    )
                });
                if !flag.load(Ordering::Relaxed) {
                    emit(json!({"type":"done","id":id,"error":result.err()}));
                }
            });
        }
        "save" | "export" | "open" | "attach" | "saveChats" | "loadChats" => {
            let handler = match cmd["cmd"].as_str() {
                Some("saveChats" | "loadChats") => chat_archive::handle,
                _ => files::handle,
            };
            thread::spawn(move || {
                emit(handler(&cmd).unwrap_or_else(|e| json!({"type":"error","error":e})));
            });
        }
        _ => {}
    }
}

fn handle_deliver(state: &IpcState, cmd: Value, emit: impl Fn(Value) + Send + 'static) {
    let fixture_target = state.test_dir.as_ref().map(|d| d.path().to_path_buf());
    let tools = state.tools.clone();
    let base = state.task_base.clone();
    let test = state.test;
    thread::spawn(move || {
        let save = || -> eminhub_desktop::Result<()> {
            let id = cmd["job"].as_str().filter(|s| s.len() == 32).ok_or("Görev seç.")?;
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

fn handle_research_task(state: &mut IpcState, cmd: Value, emit: impl Fn(Value) + Send + 'static) {
    let Some(id) = cmd["id"].as_u64() else {
        return;
    };
    let cancel = Arc::new(AtomicBool::new(false));
    let pause = Arc::new(AtomicBool::new(false));
    if let Some((_, _, previous)) = state.active_task.replace((id, cancel.clone(), pause.clone())) {
        previous.store(true, Ordering::Release);
    }
    let base = state.task_base.clone();
    let tools = state.tools.clone();
    thread::spawn(move || {
        let result = tools
            .lock()
            .map_err(|_| "Proje kilitli.")
            .and_then(|s| s.task_workspace(&cmd["projectKey"]));
        let result = result.and_then(|ws| {
            eminhub_desktop::research_task::observed(
                &ws,
                base.as_deref().ok_or("Yerel dizin bulunamadı.")?,
                &cmd,
                &cancel,
                &pause,
                &|progress| emit(json!({"type":"taskTick","id":id,"value":progress})),
            )
        });
        emit(match result {
            Ok(value) => json!({"type":"researchTask","id":id,"value":value}),
            Err(error) => json!({"type":"researchTask","id":id,"error":error}),
        });
    });
}

fn handle_models(state: &mut IpcState, cmd: Value, emit: impl Fn(Value) + Send + 'static) {
    if state.test && !state.live {
        emit(json!({"type":"models","names":[],"name":"","startup_ms":state.launch.elapsed().as_millis()}));
        return;
    }
    let start = cmd["cmd"] == "start";
    if start
        && !state
            .server
            .as_mut()
            .is_some_and(|p| matches!(p.try_wait(), Ok(None)))
    {
        state.server = start_local().ok();
    }
    thread::spawn(move || {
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
