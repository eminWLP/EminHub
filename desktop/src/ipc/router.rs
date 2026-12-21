use super::{
    fixtures,
    handlers::{
        IpcState, handle_board, handle_chat, handle_cloud, handle_deliver, handle_models,
        handle_research_task, handle_tool,
    },
    workers::{busy_reply, enqueue},
};
use crate::{chat_archive, files};
use serde_json::{Value, json};
use std::sync::{atomic::Ordering, mpsc};
use tao::{event_loop::ControlFlow, window::Window};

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
            fixtures::handle_fixture(state, emit)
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
                flag.store(true, Ordering::Release);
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
