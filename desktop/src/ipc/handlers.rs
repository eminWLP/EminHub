#[cfg(test)]
use super::workers::WorkerPool;
use super::{
    approval,
    workers::{WorkQueues, busy_reply, enqueue},
};
use crate::{AppConfig, Ui, free_ai, project_draft, recovery, tools};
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

pub(super) fn handle_cloud(
    state: &IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
    if state.config.test {
        emit(json!({"type":"freeAI","error":"Deneme · ağ kapalı"}));
        return;
    }
    if state.cloud_busy.swap(true, Ordering::AcqRel) {
        emit(busy_reply(&cmd));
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

pub(super) fn handle_board(
    state: &IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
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

pub(super) fn handle_tool(
    state: &IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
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

pub(super) fn handle_chat(
    state: &mut IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
    let flag = Arc::new(AtomicBool::new(false));
    let worker_flag = flag.clone();
    let accepted = enqueue(&state.workers.long, emit, busy_reply(&cmd), move |emit| {
        let id = &cmd["id"];
        if worker_flag.load(Ordering::Acquire) {
            emit(json!({"type":"done","id":id,"code":"cancelled","error":"İstek iptal edildi."}));
            return;
        }
        let result = eminhub_desktop::chat::prompt(&cmd).and_then(|request| {
            model::ask_with_progress(
                &request,
                &worker_flag,
                |text| emit(json!({"type":"chunk","id":id,"text":text})),
                |ms| emit(json!({"type":"queue","id":id,"wait_ms":ms})),
            )
        });
        if worker_flag.load(Ordering::Acquire) {
            emit(json!({"type":"done","id":id,"code":"cancelled","error":"İstek iptal edildi."}));
        } else {
            emit(json!({"type":"done","id":id,"error":result.err()}));
        }
    });
    if accepted && let Some(old) = state.active.replace(flag) {
        old.store(true, Ordering::Release);
    }
}

pub(super) fn handle_deliver(
    state: &IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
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

pub(super) fn handle_research_task(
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

pub(super) fn handle_models(
    state: &mut IpcState,
    cmd: Value,
    emit: impl Fn(Value) + Send + Clone + 'static,
) {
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
        match approval::start_local() {
            Ok(child) => state.server = Some(child),
            Err(error) => {
                emit(json!({"type":"models","error":error}));
                return;
            }
        }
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
#[path = "tests.rs"]
mod tests;
