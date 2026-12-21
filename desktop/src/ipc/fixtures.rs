use super::handlers::IpcState;
use serde_json::{Value, json};

// The packaged WebView self-test also uses this fixture. Routing gates it on
// AppConfig::test; failures are reported to that self-test.
pub(super) fn handle_fixture(state: &IpcState, emit: impl Fn(Value)) {
    let result = (|| -> eminhub_desktop::Result<Value> {
        let dir = state.test_dir.as_ref().ok_or("Test dizini yok.")?;
        let root = dir.path().join("Demo");
        std::fs::create_dir_all(&root).map_err(|_| "Test dizini oluşturulamadı.")?;
        std::fs::write(root.join("sample.md"), "Başlık\nUmurlu")
            .and_then(|_| std::fs::write(root.join("first.md"), "satır\n".repeat(50000)))
            .map_err(|_| "Test dosyaları yazılamadı.")?;
        let ws = eminhub_desktop::workspace::Workspace::new(&root)?;
        let key = ws.project_key()?;
        state
            .tools
            .lock()
            .map_err(|_| "Test araç kilidi açılamadı.")?
            .resume_project(&json!({"path":root,"key":key}))
    })();
    emit(match result {
        Ok(value) => json!({"type":"taskFixture","value":value}),
        Err(error) => json!({"type":"taskFixture","error":error}),
    });
}
