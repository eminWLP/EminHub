#![windows_subsystem = "windows"]
mod archive;
mod chat_archive;
mod files;
mod free_ai;
mod ipc;
mod project_draft;
mod recovery;
mod tools;

use eminhub_desktop::{csp_hash, model};
use serde_json::Value;
use std::{
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, Ordering},
    },
    thread,
};
use tao::{
    dpi::LogicalSize,
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder},
    window::WindowBuilder,
};
use wry::{WebContext, WebViewBuilder};

enum Ui {
    Request(Value, &'static str),
    Reply(Value),
    Progress(u64),
    Timeout,
}

const NORMAL_IPC_LIMIT: usize = 1024 * 1024;
const CHAT_IPC_LIMIT: usize = 4 * 1024 * 1024 + 65536;
const ARCHIVE_IPC_LIMIT: usize = 20 * 1024 * 1024;
const VIDEO_IPC_LIMIT: usize = 9 * 1024 * 1024;

fn trusted_ipc_source(uri: &str, bytes: usize) -> bool {
    uri == "about:blank" && bytes <= ARCHIVE_IPC_LIMIT
}

// The small ASCII header is used only to correlate a rejection. The worker
// still parses and validates the JSON payload before dispatching any command.
fn split_envelope(raw: &str) -> (&str, Option<&str>) {
    if raw.starts_with("EH1|") {
        let end = raw.as_bytes()[..raw.len().min(128)]
            .iter()
            .position(|b| *b == b'\n');
        if let Some(end) = end {
            return (&raw[end + 1..], Some(&raw[..end]));
        }
    }
    (raw, None)
}

fn queue_raw(
    sender: &std::sync::mpsc::SyncSender<String>,
    raw: String,
    reject: impl FnOnce(Value),
) {
    if let Err(error) = sender.try_send(raw) {
        let raw = match error {
            std::sync::mpsc::TrySendError::Full(raw)
            | std::sync::mpsc::TrySendError::Disconnected(raw) => raw,
        };
        let (_, header) = split_envelope(&raw);
        let fields: Vec<_> = header.unwrap_or_default().split('|').collect();
        let field = |i: usize| fields.get(i).copied().unwrap_or_default();
        let number = |i: usize| field(i).parse::<u64>().ok();
        let job = number(5)
            .map(Value::from)
            .unwrap_or_else(|| Value::from(field(5)));
        let cmd = serde_json::json!({"cmd":field(1),"id":number(2),"ticket":number(3),
            "action":field(4),"job":job});
        reject(if header.is_some() {
            ipc::busy_reply(&cmd)
        } else {
            serde_json::json!({"type":"error","error":"IPC kuyruğu dolu. Yeniden dene."})
        });
    }
}

fn allowed_request(cmd: &Value, bytes: usize) -> bool {
    let limit = match cmd["cmd"].as_str() {
        Some("saveChats") => ARCHIVE_IPC_LIMIT,
        Some("deliver") => VIDEO_IPC_LIMIT,
        Some("send" | "save" | "export") => CHAT_IPC_LIMIT,
        _ => NORMAL_IPC_LIMIT,
    };
    bytes <= limit
}

// JSON.parse preserves JSON object semantics, including keys such as __proto__.
fn receive_script(value: &Value) -> Result<String, serde_json::Error> {
    let json = serde_json::to_string(value)?;
    let literal = serde_json::to_string(&json)?
        .replace('<', "\\u003c")
        .replace('>', "\\u003e")
        .replace('&', "\\u0026")
        .replace('\u{2028}', "\\u2028")
        .replace('\u{2029}', "\\u2029");
    Ok(format!("window.receive(JSON.parse({literal}))"))
}

#[derive(Clone, Copy)]
pub(crate) struct AppConfig {
    test: bool,
    board_test: bool,
    live: bool,
    cancel_test: bool,
    real_cancel: bool,
    device_cancel: bool,
    compact: bool,
    tasks_enabled: bool,
    timings: bool,
}

impl AppConfig {
    fn from_args() -> Self {
        let args: Vec<_> = std::env::args().collect();
        let has = |arg: &str| args.iter().any(|a| a == arg);
        let board_test = has("--board-test");
        let test = board_test || has("--self-test");
        let live = test && has("--live");
        let real_cancel = live && has("--live-cancel");
        let device_cancel = live && !real_cancel && has("--device-cancel-test");
        Self {
            test,
            board_test,
            live,
            real_cancel,
            device_cancel,
            cancel_test: device_cancel || real_cancel || (live && has("--cancel-test")),
            compact: test && has("--compact"),
            tasks_enabled: !has("--no-research-tasks"),
            timings: has("--timings"),
        }
    }
}

// Insert each template slot once, without interpreting markers inside assets.
fn fill_template(template: &str, slots: &[(&str, &str)]) -> Result<String, &'static str> {
    if slots
        .iter()
        .any(|(marker, _)| template.matches(marker).count() != 1)
    {
        return Err("HTML şablon alanları geçersiz.");
    }
    let mut rest = template;
    let mut output =
        String::with_capacity(template.len() + slots.iter().map(|(_, s)| s.len()).sum::<usize>());
    while let Some((offset, marker, value)) = slots
        .iter()
        .filter_map(|(marker, value)| rest.find(marker).map(|offset| (offset, *marker, *value)))
        .min_by_key(|(offset, _, _)| *offset)
    {
        output.push_str(&rest[..offset]);
        output.push_str(value);
        rest = &rest[offset + marker.len()..];
    }
    output.push_str(rest);
    Ok(output)
}

fn normalized_hash(source: &str) -> String {
    csp_hash(&source.replace("\r\n", "\n").replace('\r', "\n"))
}

fn build_html(config: AppConfig) -> Result<String, &'static str> {
    let board = fill_template(
        include_str!("board.js"),
        &[
            ("/*TASKS*/", include_str!("tasks.js")),
            ("/*BRIDGE*/", include_str!("bridge.js")),
        ],
    )?;
    let app = concat!(
        include_str!("app.js"),
        include_str!("chat.js"),
        include_str!("code.js"),
        include_str!("tools.js"),
        include_str!("vault.js"),
    );
    // Test scripts are a separate script element and never enter production HTML.
    let mut script_hashes = Vec::new();
    let test_assets = if config.test {
        let checks = if config.board_test {
            include_str!("board_check.js")
        } else {
            include_str!("check.js")
        };
        let flags = format!(
            "const liveTest={},cancelTest={},realCancel={},deviceCancel={},compactTest={},expectedVersion='{}';",
            config.live,
            config.cancel_test,
            config.real_cancel,
            config.device_cancel,
            config.compact,
            env!("CARGO_PKG_VERSION"),
        );
        let source = format!(
            "\n{flags}\n{}\n{checks}\nconst testReceive=window.receive;\nwindow.receive=v=>{{lastTestEvent=v?.type;return testReceive(v)}};\n",
            include_str!("test_renderer.js")
        );
        script_hashes.push(normalized_hash(&source));
        format!("<script>{source}</script>")
    } else {
        String::new()
    };
    let bootstrap = if config.test {
        let source = r#"
        let lastTestEvent='none';
        const reportTestFailure = reason => {
            window.ipc.postMessage(JSON.stringify({cmd:'checked',ok:false,
                timings:{reason,stage:typeof stage==='number'?stage:null,
                    started:typeof started==='boolean'?started:null,lastTestEvent}}));
        };
        window.addEventListener('error', e => reportTestFailure(String(e.message).slice(0,160)));
        window.addEventListener('unhandledrejection', () => reportTestFailure('unhandled rejection'));
        setTimeout(() => {
            if (typeof liveTest === 'undefined' || !liveTest) reportTestFailure('test watchdog');
        }, 22000);
        "#;
        script_hashes.push(normalized_hash(source));
        format!("<script>{source}</script>")
    } else {
        String::new()
    };
    let address = model::local_address()?;
    let html = fill_template(
        include_str!("index.html"),
        &[
            (
                "{{tasksHidden}}",
                if config.tasks_enabled { "" } else { "hidden" },
            ),
            ("{{studioVersion}}", env!("CARGO_PKG_VERSION")),
            ("127.0.0.1:11434", &address),
            (
                "{{start}}",
                if config.board_test { "board" } else { "chat" },
            ),
            ("<!--BOARD-->", include_str!("board.html")),
            ("/*BOARDJS*/", &board),
            (
                "/*CSS*/",
                concat!(include_str!("style.css"), "\n", include_str!("board.css")),
            ),
            ("/*JS*/", app),
            ("/*TASKJS*/", include_str!("research_task.js")),
            ("<!--TEST_BOOTSTRAP-->", &bootstrap),
            ("<!--TEST_ASSETS-->", &test_assets),
        ],
    )?
    .replace("\r\n", "\n");
    let studio = format!(
        "{app}\r\n{}\r\ndocument.addEventListener('DOMContentLoaded',()=>{{create();send('resume')}},{{once:true}});\r\n{board}",
        include_str!("research_task.js")
    );
    script_hashes.push(normalized_hash(&studio));
    let scripts = script_hashes.join(" ");
    let styles = normalized_hash(concat!(
        include_str!("style.css"),
        "\n",
        include_str!("board.css")
    ));
    let policy = format!(
        "default-src 'none'; script-src {scripts}; script-src-attr 'none'; style-src {styles}; style-src-attr 'none'; media-src blob:; connect-src 'none'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'"
    );
    fill_template(&html, &[("{{CSP}}", &policy)])
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if let Err(error) = run() {
        if !AppConfig::from_args().test {
            let message = if wry::webview_version().is_err() {
                "Microsoft Edge WebView2 Runtime bulunamadı. Windows uygulama ayarlarından WebView2 kurulumunu denetle. Gerekirse Microsoft'un resmi WebView2 kurulum aracını kullan."
            } else {
                "Studio başlatılamadı. ZIP dosyasının tamamını yazılabilir bir klasöre çıkar. Sorun sürerse önceki çalışan sürümü kullan."
            };
            rfd::MessageDialog::new()
                .set_level(rfd::MessageLevel::Error)
                .set_title(concat!("EminHub Studio ", env!("CARGO_PKG_VERSION")))
                .set_description(message)
                .show();
        }
        return Err(error);
    }
    Ok(())
}

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let launch = std::time::Instant::now();
    let events = EventLoopBuilder::<Ui>::with_user_event().build();
    use tao::{platform::windows::WindowBuilderExtWindows, window::Icon};
    let small = Icon::from_rgba(
        include_bytes!(concat!(env!("OUT_DIR"), "/brand32.rgba")).to_vec(),
        32,
        32,
    )?;
    let large = Icon::from_rgba(
        include_bytes!(concat!(env!("OUT_DIR"), "/brand64.rgba")).to_vec(),
        64,
        64,
    )?;
    let config = AppConfig::from_args();
    let compact = config.compact;
    let test = config.test;
    let window = WindowBuilder::new()
        .with_window_icon(Some(small))
        .with_taskbar_icon(Some(large))
        .with_title(concat!("EminHub Studio ", env!("CARGO_PKG_VERSION")))
        .with_inner_size(if compact {
            LogicalSize::new(620., 510.)
        } else {
            LogicalSize::new(1150., 780.)
        })
        .with_min_inner_size(LogicalSize::new(620., 510.))
        .build(&events)?;
    let tx = events.create_proxy();
    let ipc_proxy = tx.clone();
    let reject_proxy = tx.clone();
    let (raw_tx, raw_rx) = std::sync::mpsc::sync_channel::<String>(16);
    thread::Builder::new()
        .name("studio-ipc-parser".into())
        .spawn(move || {
            let mut limiter = ipc::RateLimiter::default();
            for raw in raw_rx {
                let (payload, _) = split_envelope(&raw);
                let Ok(cmd) = serde_json::from_str::<Value>(payload) else {
                    continue;
                };
                if let Some(route) = ipc::route(&cmd) {
                    if !allowed_request(&cmd, payload.len()) {
                        let mut reply = ipc::busy_reply(&cmd);
                        reply["code"] = Value::from("too_large");
                        reply["error"] = Value::from("IPC mesajı çok büyük.");
                        reply["message"] = reply["error"].clone();
                        let _ = ipc_proxy.send_event(Ui::Reply(reply));
                    } else if limiter.allow(route) {
                        let _ = ipc_proxy.send_event(Ui::Request(cmd, route));
                    } else {
                        let _ = ipc_proxy.send_event(Ui::Reply(ipc::rate_limited_reply(&cmd)));
                    }
                }
            }
        })?;
    if test {
        let timer = tx.clone();
        thread::spawn(move || {
            thread::sleep(std::time::Duration::from_secs(if config.live {
                270
            } else {
                25
            }));
            let _ = timer.send_event(Ui::Timeout);
        });
    }
    let mut context = WebContext::new(Some(
        std::env::temp_dir()
            .join("EminHub-WebView")
            .join(std::process::id().to_string()),
    ));
    let html = build_html(config)?;
    let first_navigation = AtomicBool::new(true);
    let view = WebViewBuilder::new_with_web_context(&mut context)
        .with_incognito(true)
        .with_devtools(false)
        .with_navigation_handler(move |s| {
            (s == "about:blank" || s.starts_with("data:text/html;charset=utf-8;base64,"))
                && first_navigation.swap(false, Ordering::Relaxed)
        })
        .with_new_window_req_handler(|_, _| wry::NewWindowResponse::Deny)
        .with_ipc_handler(move |req| {
            let (payload, _) = split_envelope(req.body());
            if !trusted_ipc_source(&req.uri().to_string(), payload.len()) {
                return;
            }
            queue_raw(&raw_tx, req.into_body(), |reply| {
                let _ = reject_proxy.send_event(Ui::Reply(reply));
            });
        })
        .with_html(html)
        .build(&window)?;

    let test_dir = if test {
        Some(tempfile::tempdir()?)
    } else {
        None
    };
    let mut initial = tools::Tools::default();
    initial.vault = test_dir.as_ref().map(|d| d.path().to_owned());
    let task_base = initial
        .vault
        .clone()
        .or_else(|| std::env::var_os("LOCALAPPDATA").map(std::path::PathBuf::from));
    let tools = Arc::new(Mutex::new(initial));
    let recovery_tx = if !test {
        ipc::spawn_recovery(tools.clone(), tx.clone())
    } else {
        let (sender, _) = std::sync::mpsc::sync_channel(1);
        sender
    };
    let mut state = ipc::IpcState {
        config,
        workers: ipc::WorkQueues::new()?,
        launch,
        cloud_busy: Arc::new(AtomicBool::new(false)),
        active: None,
        test_dir,
        task_base,
        active_task: None,
        tools,
        recovery_tx,
        server: None,
    };

    let progress = Arc::new(ipc::ProgressMailbox::default());
    events.run(move |event, _, control| {
        *control = ControlFlow::Wait;
        let _keep_alive = (&window, &context);
        match event {
            Event::UserEvent(Ui::Timeout) => std::process::exit(3),
            Event::WindowEvent {
                event: WindowEvent::CloseRequested,
                ..
            } => {
                let _ = view.evaluate_script("window.receive({type:'close'})");
            }
            Event::UserEvent(Ui::Reply(v)) => match receive_script(&v) {
                Ok(script) => {
                    let _ = view.evaluate_script(&script);
                }
                Err(_) => eprintln!("IPC yanıtı serileştirilemedi."),
            },
            Event::UserEvent(Ui::Progress(id)) => {
                if let Some(value) = progress.take(id)
                    && let Ok(script) = receive_script(&value)
                {
                    let _ = view.evaluate_script(&script);
                }
            }
            Event::UserEvent(Ui::Request(cmd, route)) => {
                let proxy = tx.clone();
                let progress = progress.clone();
                let emit = move |v: Value| {
                    if v["type"] == "taskTick"
                        && let Some(id) = v["id"].as_u64()
                    {
                        progress.publish(id, v, |id| {
                            let _ = proxy.send_event(Ui::Progress(id));
                        });
                    } else {
                        let _ = proxy.send_event(Ui::Reply(v));
                    }
                };
                ipc::dispatch(&mut state, &window, control, cmd, route, emit);
            }
            _ => {}
        }
    })
}

#[cfg(test)]
#[path = "main_tests.rs"]
mod tests;
