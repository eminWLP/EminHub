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
        let cmd = serde_json::json!({"cmd":field(1),"id":number(2),"ticket":number(3),
            "action":field(4),"job":number(5)});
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
            for raw in raw_rx {
                let (payload, _) = split_envelope(&raw);
                let Ok(cmd) = serde_json::from_str::<Value>(payload) else {
                    continue;
                };
                if allowed_request(&cmd, payload.len())
                    && let Some(route) = ipc::route(&cmd)
                {
                    let _ = ipc_proxy.send_event(Ui::Request(cmd, route));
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
            Event::UserEvent(Ui::Request(cmd, route)) => {
                let proxy = tx.clone();
                let emit = move |v| {
                    let _ = proxy.send_event(Ui::Reply(v));
                };
                ipc::dispatch(&mut state, &window, control, cmd, route, emit);
            }
            _ => {}
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn template_inserts_assets_without_reinterpreting_them() {
        assert_eq!(
            fill_template(
                "A/*one*/B/*two*/",
                &[("/*one*/", "/*two*/"), ("/*two*/", "C")]
            ),
            Ok("A/*two*/BC".to_owned())
        );
        assert!(fill_template("xx", &[("missing", "")]).is_err());
        assert!(fill_template("xx", &[("x", "")]).is_err());
    }

    #[test]
    fn production_html_excludes_test_assets() {
        let mut config = AppConfig::from_args();
        config.test = false;
        let production = build_html(config).unwrap();
        assert!(!production.contains("function studioClip("));
        assert!(!production.contains("const timings={}"));
        assert!(!production.contains("'unsafe-inline'"));
        assert!(production.contains("script-src 'sha256-"));
        assert!(production.contains("style-src-attr 'none'"));
        config.test = true;
        config.board_test = false;
        let test = build_html(config).unwrap();
        assert!(test.contains("function studioClip("));
        assert!(test.contains("const timings={}"));
    }

    #[test]
    fn csp_hash_matches_sha256_base64() {
        assert_eq!(
            csp_hash("abc"),
            "'sha256-ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0='"
        );
        assert_eq!(normalized_hash("a\r\nb"), normalized_hash("a\nb"));
    }

    #[test]
    fn reply_is_a_json_string_literal_and_round_trips() {
        let value = json!({"__proto__": "</script><script>alert('x')</script>\u{2028}&"});
        let script = receive_script(&value).unwrap();
        assert!(!script.contains('<'));
        assert!(!script.contains('\u{2028}'));
        let literal = script
            .strip_prefix("window.receive(JSON.parse(")
            .unwrap()
            .strip_suffix("))")
            .unwrap();
        let json: String = serde_json::from_str(literal).unwrap();
        assert_eq!(serde_json::from_str::<Value>(&json).unwrap(), value);
    }

    #[test]
    fn ipc_limits_depend_on_command_and_source() {
        assert!(trusted_ipc_source("about:blank", ARCHIVE_IPC_LIMIT));
        assert!(!trusted_ipc_source("https://example.com", 1));
        assert!(!trusted_ipc_source("about:blank", ARCHIVE_IPC_LIMIT + 1));
        assert!(!allowed_request(
            &json!({"cmd":"tool"}),
            NORMAL_IPC_LIMIT + 1
        ));
        assert!(allowed_request(
            &json!({"cmd":"saveChats"}),
            ARCHIVE_IPC_LIMIT
        ));
        assert!(allowed_request(&json!({"cmd":"deliver"}), VIDEO_IPC_LIMIT));
        assert!(!allowed_request(
            &json!({"cmd":"deliver"}),
            VIDEO_IPC_LIMIT + 1
        ));
    }

    #[test]
    fn full_raw_queue_rejects_each_request_with_its_id() {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        let (replies, received) = std::sync::mpsc::channel();
        for id in 1..=3 {
            let replies = replies.clone();
            queue_raw(
                &tx,
                format!("EH1|send|{id}|||\n{{\"cmd\":\"send\",\"id\":{id}}}"),
                move |v| {
                    let _ = replies.send(v);
                },
            );
        }
        let raw = rx.recv().unwrap();
        let (payload, _) = split_envelope(&raw);
        let accepted: Value = serde_json::from_str(payload).unwrap();
        assert_eq!(accepted["id"], 1);
        for id in 2..=3 {
            let reply = received.recv().unwrap();
            assert_eq!(reply["type"], "done");
            assert_eq!(reply["id"], id);
            assert!(reply["error"].is_string());
        }
    }
}
