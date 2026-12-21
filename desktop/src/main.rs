#![windows_subsystem = "windows"]
mod archive;
mod chat_archive;
mod files;
mod free_ai;
mod ipc;
mod project_draft;
mod recovery;
mod tools;

use eminhub_desktop::model;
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
    Request(String),
    Reply(Value),
    Timeout,
}

fn trusted_ipc_source(uri: &str, bytes: usize) -> bool {
    // NavigateToString uses about:blank. Keep native commands restricted to
    // the embedded document and bound JSON parsing to the archive limit.
    uri == "about:blank" && bytes <= 128 * 1024 * 1024
}

#[test]
fn ipc_source_is_restricted() {
    assert!(trusted_ipc_source("about:blank", 1024));
    assert!(!trusted_ipc_source("https://example.com", 1));
    assert!(!trusted_ipc_source("about:blank#other", 1));
    assert!(!trusted_ipc_source("about:blank", 128 * 1024 * 1024 + 1));
}

fn test_renderer() -> String {
    let orbit = eminhub_desktop::delivery::GAME
        .split_once("<script>")
        .unwrap()
        .1
        .split_once("</script>")
        .unwrap()
        .0;
    let draw = orbit
        .split_once("function draw(x)")
        .unwrap()
        .1
        .split_once("function move")
        .unwrap()
        .0;
    let render = orbit.split_once("async function renderClip(){").unwrap().1;
    format!(
        "async function studioClip(c){{const g=c.getContext('2d');function draw(x){draw} {render}"
    )
}

fn build_html(
    tasks_enabled: bool,
    test: bool,
    board_test: bool,
    live: bool,
    cancel_test: bool,
    real_cancel: bool,
    device_cancel: bool,
) -> String {
    let renderer = if test { test_renderer() } else { String::new() };
    let board = include_str!("board.js")
        .replace("/*TASKS*/", include_str!("tasks.js"))
        .replace("/*BRIDGE*/", include_str!("bridge.js"));
    let app = concat!(
        include_str!("app.js"),
        include_str!("chat.js"),
        include_str!("code.js"),
        include_str!("tools.js"),
        include_str!("vault.js"),
    );
    let html = include_str!("index.html")
        .replace("/*RENDERER*/", &renderer)
        .replace("{{tasksHidden}}", if tasks_enabled { "" } else { "hidden" })
        .replace("/*TASKJS*/", include_str!("research_task.js"))
        .replace("{{studioVersion}}", env!("CARGO_PKG_VERSION"))
        .replace(
            "127.0.0.1:11434",
            &model::local_address().unwrap_or_default(),
        )
        .replace("{{start}}", if board_test { "board" } else { "chat" })
        .replace("<!--BOARD-->", include_str!("board.html"))
        .replace("/*BOARDJS*/", &board)
        .replace(
            "/*CSS*/",
            concat!(include_str!("style.css"), "\n", include_str!("board.css")),
        )
        .replace("/*JS*/", app);
    if test {
        html.replace(
            "</script>",
            &format!(
                "\nconst liveTest={live},cancelTest={cancel_test},realCancel={real_cancel},deviceCancel={device_cancel},compactTest={},expectedVersion='{}';\n{}\n</script>",
                std::env::args().any(|arg| arg == "--compact"),
                env!("CARGO_PKG_VERSION"),
                if board_test {
                    include_str!("board_check.js")
                } else {
                    include_str!("check.js")
                }
            ),
        )
    } else {
        html
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if let Err(error) = run() {
        if !std::env::args().any(|arg| arg == "--self-test") {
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
    let board_test = std::env::args().any(|arg| arg == "--board-test");
    let test = board_test || std::env::args().any(|arg| arg == "--self-test");
    let compact = test && std::env::args().any(|arg| arg == "--compact");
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
    let live = test && std::env::args().any(|arg| arg == "--live");
    let real_cancel = live && std::env::args().any(|arg| arg == "--live-cancel");
    let device_cancel =
        live && !real_cancel && std::env::args().any(|arg| arg == "--device-cancel-test");
    let cancel_test = device_cancel
        || real_cancel
        || (live && std::env::args().any(|arg| arg == "--cancel-test"));
    if test {
        let timer = tx.clone();
        thread::spawn(move || {
            thread::sleep(std::time::Duration::from_secs(if live { 270 } else { 25 }));
            let _ = timer.send_event(Ui::Timeout);
        });
    }
    let mut context = WebContext::new(Some(
        std::env::temp_dir()
            .join("EminHub-WebView")
            .join(std::process::id().to_string()),
    ));
    let tasks_enabled = !std::env::args().any(|arg| arg == "--no-research-tasks");
    let html = build_html(
        tasks_enabled,
        test,
        board_test,
        live,
        cancel_test,
        real_cancel,
        device_cancel,
    );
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
            if !trusted_ipc_source(&req.uri().to_string(), req.body().len()) {
                return;
            }
            let _ = ipc_proxy.send_event(Ui::Request(req.into_body()));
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
        let (sender, _) = std::sync::mpsc::channel();
        sender
    };
    let mut state = ipc::IpcState {
        test,
        live,
        tasks_enabled,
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
            Event::UserEvent(Ui::Reply(v)) => {
                let _ = view.evaluate_script(&format!("window.receive({v})"));
            }
            Event::UserEvent(Ui::Request(raw)) => {
                let Ok(cmd) = serde_json::from_str::<Value>(&raw) else {
                    return;
                };
                let proxy = tx.clone();
                let emit = move |v| {
                    let _ = proxy.send_event(Ui::Reply(v));
                };
                ipc::dispatch(&mut state, &window, control, cmd, emit);
            }
            _ => {}
        }
    })
}
