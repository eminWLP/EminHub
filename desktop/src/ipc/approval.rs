use eminhub_desktop::model;
use std::{path::PathBuf, process::Child};

pub(crate) fn approve_external(text: &str) -> eminhub_desktop::Result<bool> {
    crate::free_ai::preview::show(text)
}

pub(super) fn start_local() -> eminhub_desktop::Result<Child> {
    let approval = rfd::MessageDialog::new()
        .set_title("Yerel Ollama başlatma")
        .set_description("Studio yerel Ollama sunucusunu başlatsın mı?")
        .set_buttons(rfd::MessageButtons::YesNo)
        .show();
    if approval != rfd::MessageDialogResult::Yes {
        return Err("Ollama başlatma onaylanmadı.");
    }
    use std::os::windows::process::CommandExt;
    let dir = std::env::var_os("LOCALAPPDATA").ok_or("Yerel uygulama dizini bulunamadı.")?;
    std::process::Command::new(PathBuf::from(dir).join("Programs/Ollama/ollama.exe"))
        .arg("serve")
        .env("OLLAMA_HOST", model::local_address()?)
        .env("OLLAMA_NO_CLOUD", "1")
        .env("OLLAMA_CONTEXT_LENGTH", "4096")
        .creation_flags(0x08000000)
        .spawn()
        .map_err(|_| "Ollama başlatılamadı. Kurulumu kontrol et.")
}
