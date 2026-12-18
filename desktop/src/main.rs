#![windows_subsystem = "windows"]
mod chat_archive;
mod files;
use eminhub_desktop::model;
mod archive;
mod recovery;
mod tools;
use serde_json::{Value, json};
use std::{
    sync::{
        Arc,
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

fn start_local() -> std::io::Result<std::process::Child> {
    use std::os::windows::process::CommandExt;
    let dir = std::env::var_os("LOCALAPPDATA").ok_or(std::io::ErrorKind::NotFound)?;
    std::process::Command::new(std::path::PathBuf::from(dir).join("Programs/Ollama/ollama.exe"))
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
    let compact = std::env::args().any(|arg| arg == "--self-test")
        && std::env::args().any(|arg| arg == "--compact");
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
    let ipc = tx.clone();
    let test = std::env::args().any(|arg| arg == "--self-test");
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
    let html = include_str!("index.html")
        .replace("{{studioVersion}}", env!("CARGO_PKG_VERSION"))
        .replace(
            "127.0.0.1:11434",
            &model::local_address().unwrap_or_default(),
        )
        .replace("/*CSS*/", include_str!("style.css"))
        .replace("/*JS*/", include_str!("app.js"));
    let html = if test {
        html.replace(
            "</script>",
            &format!(
                "\nconst liveTest={live},cancelTest={cancel_test},realCancel={real_cancel},deviceCancel={device_cancel},expectedVersion='{}';\n{}\n</script>",
                env!("CARGO_PKG_VERSION"),
                include_str!("check.js")
            ),
        )
    } else {
        html
    };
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
            let _ = ipc.send_event(Ui::Request(req.into_body()));
        })
        .with_html(html)
        .build(&window)?;
    let mut active: Option<Arc<AtomicBool>> = None;
    let mut test_dir = if test {
        Some(tempfile::tempdir()?)
    } else {
        None
    };
    let mut initial = tools::Tools::default();
    initial.vault = test_dir.as_ref().map(|d| d.path().to_owned());
    let tools = Arc::new(std::sync::Mutex::new(initial));
    let (recovery_tx, recovery_rx) = std::sync::mpsc::channel::<Value>();
    let state = tools.clone();
    let reply = tx.clone();
    if !test {
        thread::spawn(move || {
            for mut command in recovery_rx {
                let result = recovery::home().and_then(|root| {
                    let mut locked = state.lock().map_err(|_| "Kasa kilitli.")?;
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
    }
    let mut server: Option<std::process::Child> = None;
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
                match cmd["cmd"].as_str().unwrap_or_default() {
                    "resume" | "remember" if !test => {
                        let _ = recovery_tx.send(cmd);
                    }
                    "tool" => {
                        let tools = tools.clone();
                        thread::spawn(move || {
                            let result = tools
                                .lock()
                                .map_err(|_| "Araç kilitli.")
                                .and_then(|mut state| state.handle(&cmd));
                            emit(match result {
                                Ok(value) => json!({"type":"tool","value":value}),
                                Err(e) => json!({"type":"tool","error":e}),
                            })
                        });
                    }
                    "theme"=>window.set_theme(Some(if cmd["dark"]==true{tao::window::Theme::Dark}else{tao::window::Theme::Light})),
"hardware"=>{thread::spawn(move||{emit(json!({"type":"hardware","gpu":eminhub_desktop::gpu::monitor().ok()}))});}
"checked" if test => {
                        if (live || std::env::args().any(|arg| arg == "--timings")) && cmd["ok"] == true {
                            use std::io::Write;
                            let _ = writeln!(std::io::stdout(), "Studio timings: {}", cmd["timings"]);
                        }
                        drop(test_dir.take());
                        std::process::exit(if cmd["ok"] == true { 0 } else { 2 })
                    }
                    "exit" => {
                        if let Some(mut child) = server.take() {
                            let _ = child.kill();
                            let _ = child.wait();
                        }
                        *control = ControlFlow::Exit;
                    }
                    "models" | "start" => {
                        if test && !live {
                            emit(json!({"type":"models","names":[],"name":"","startup_ms":launch.elapsed().as_millis()}));
                            return;
                        }
                        let start = cmd["cmd"] == "start";
                        if start
                            && !server
                                .as_mut()
                                .is_some_and(|p| matches!(p.try_wait(), Ok(None)))
                        {
                            server = start_local().ok();
                        }
                        thread::spawn(move || {
                            let name = std::env::var("EMINHUB_NAME").unwrap_or_default();
                            let name = name
                                .split_whitespace()
                                .take(2)
                                .collect::<Vec<_>>()
                                .join(" ");
                            let name: String = name.chars().take(22).collect();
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
                            })
                        });
                    }
                    "stop" => {
                        if let Some(flag) = active.take() {
                            flag.store(true, Ordering::Relaxed)
                        }
                    }
                    "send" => {
                        let flag = Arc::new(AtomicBool::new(false));
                        if let Some(old) = active.replace(flag.clone()) {
                            old.store(true, Ordering::Relaxed)
                        }
                        thread::spawn(move || {
                            let id = &cmd["id"];
                            let result = eminhub_desktop::chat::prompt(&cmd).and_then(|request| {
                                model::ask_with_progress(&request, &flag, |text| {
                                    emit(json!({"type":"chunk","id":id,"text":text}))
                                }, |ms| emit(json!({"type":"queue","id":id,"wait_ms":ms})))
                            });
                            if !flag.load(Ordering::Relaxed) {
                                emit(json!({"type":"done","id":id,"error":result.err()}))
                            }
                        });
                    }
                    "save" | "export" | "open" | "attach" | "saveChats" | "loadChats" => {
                        let handler = match cmd["cmd"].as_str() {
                            Some("saveChats" | "loadChats") => chat_archive::handle,
                            _ => files::handle,
                        };
                        thread::spawn(move || {
                            emit(
                                handler(&cmd)
                                    .unwrap_or_else(|e| json!({"type":"error","error":e})),
                            );
                        });
                    }
                    _ => {}
                }
            }
            _ => {}
        }
    })
}
