use super::Tools;
use eminhub_desktop::{Result, handoff};
use rfd::FileDialog;
use serde_json::Value;

impl Tools {
    pub(super) fn handle_handoff(&self, kind: &str, v: &Value) -> Result<Value> {
        let ws = self
            .workspace
            .as_ref()
            .ok_or("Dosyalarda ara bölümünden proje seç.")?;
        if v["projectKey"] != ws.project_key()? {
            return Err("Önce bu projeye ait sohbet alanını seç.");
        }
        let dialog = FileDialog::new().add_filter("Görev kaydı", &["json"]);
        if kind == "handoffSave" {
            let Some(target) = dialog
                .set_title("Proje dışına düz metin olarak kaydet")
                .set_file_name("EminHub-gorev.json")
                .save_file()
            else {
                return Ok(Value::Null);
            };
            return handoff::save_task(ws, v, &target);
        }
        let Some(source) = dialog.pick_file() else {
            return Ok(Value::Null);
        };
        handoff::review_task(ws, &source)
    }
}
