use std::sync::atomic::{AtomicBool, Ordering};
use tao::{
    event::Event,
    event_loop::{ControlFlow, EventLoopBuilder},
    window::WindowBuilder,
};
use wry::{WebContext, WebViewBuilder};
fn main() {
    let tmp = tempfile::tempdir().unwrap();
    let events = EventLoopBuilder::<String>::with_user_event().build();
    let ipc = events.create_proxy();
    let window = WindowBuilder::new()
        .with_visible(false)
        .build(&events)
        .unwrap();
    let mut context = WebContext::new(Some(tmp.path().to_owned()));
    let first = AtomicBool::new(true);
    let html=include_str!("../../scripts/orbit.html").replace("<meta charset",r#"<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:"><meta charset"#).replace("</html>",r#"
 <script>
 (async()=>{
 for(const [direction,expected] of [['left','Kaybettin'],['right','Kazandın']]){
 $('start').click();
 for(let i=0;i<3;i++)$(direction).click();
 if($('result').textContent!==expected)throw Error('game');
 }
 window.ipc.postMessage(JSON.stringify(await renderClip()));
 })().catch(e=>window.ipc.postMessage(JSON.stringify({error:String(e)})));
 </script></html>"#);
    let view = WebViewBuilder::new_with_web_context(&mut context)
        .with_incognito(true)
        .with_devtools(false)
        .with_navigation_handler(move |s| {
            (s == "about:blank" || s.starts_with("data:text/html;charset=utf-8;base64,"))
                && first.swap(false, Ordering::Relaxed)
        })
        .with_new_window_req_handler(|_, _| wry::NewWindowResponse::Deny)
        .with_ipc_handler(move |r| {
            if r.body().len() < 2000000 {
                let _ = ipc.send_event(r.into_body());
            }
        })
        .with_html(html)
        .build(&window)
        .unwrap();
    let end = std::time::Instant::now() + std::time::Duration::from_secs(15);
    events.run(move |e, _, control| {
        let _keep = (&view, &window, &tmp);
        *control = ControlFlow::WaitUntil(end);
        if let Event::UserEvent(msg) = e {
            println!("{}", msg);
            *control = ControlFlow::Exit
        } else if std::time::Instant::now() >= end {
            *control = ControlFlow::Exit
        }
    })
}
