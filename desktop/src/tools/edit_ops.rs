use super::Tools;
use eminhub_desktop::{Result, edit::Plan};
use rfd::FileDialog;
use serde_json::{Value, json};

impl Tools {
    pub(super) fn handle_recover(&mut self, kind: &str) -> Result<Value> {
        let ws = self
            .workspace
            .as_ref()
            .ok_or("Önce proje klasörünü seç.")?;
        if kind == "recoverReview" {
            let Some(path) = FileDialog::new()
                .add_filter("İşlem günlüğü", &["json"])
                .pick_file()
            else {
                return Ok(Value::Null);
            };
            let plan = Plan::from_journal(ws, &path)?;
            let preview = plan.recovery_preview(ws);
            self.recovery = Some(plan);
            return Ok(preview);
        }
        let plan = self.recovery.take().ok_or("Önce günlüğü incele.")?;
        let Some(parent) = FileDialog::new()
            .set_title("Proje dışında kurtarma klasörü seç")
            .pick_folder()
        else {
            return Ok(Value::Null);
        };
        let folder = plan.export_originals(ws, &parent)?;
        Ok(json!({"info": format!("Özgün metinler kaydedildi · {}", folder.display())}))
    }

    pub(super) fn handle_edit(&mut self, kind: &str, v: &Value) -> Result<Value> {
        let ws = self
            .workspace
            .as_ref()
            .ok_or("Önce proje klasörünü seç.")?;
        if kind == "editApply" {
            let plan = self.pending.take().ok_or("Önce değişikliği incele.")?;
            let Some(path) = FileDialog::new()
                .set_title("Onayla ve günlük için proje dışında yeni bir dosya seç")
                .set_file_name("Studio-islem.json")
                .add_filter("JSON", &["json"])
                .save_file()
            else {
                return Ok(Value::Null);
            };
            let count = plan.apply(ws, &path)?;
            return Ok(json!({"info": format!("{count} dosya güncellendi. Günlük · {}", path.display())}));
        }
        self.pending = None;
        let plan = if kind == "undoReview" {
            let Some(p) = FileDialog::new().add_filter("JSON", &["json"]).pick_file() else {
                return Ok(Value::Null);
            };
            Plan::undo(ws, &p)?
        } else {
            let names = v["paths"]
                .as_str()
                .unwrap_or_default()
                .lines()
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .collect::<Vec<_>>();
            Plan::replace(
                ws,
                &names,
                v["from"].as_str().ok_or("Kaynak gerekli.")?,
                v["to"].as_str().ok_or("Metin gerekli.")?,
            )?
        };
        let preview = plan.preview();
        self.pending = Some(plan);
        Ok(json!({"changes": preview}))
    }
}
