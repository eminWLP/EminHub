use super::Tools;
use eminhub_desktop::{Result, edit::Plan};
use rfd::FileDialog;
use serde_json::{Value, json};

impl Tools {
    pub(super) fn handle_code(&mut self, kind: &str, v: &Value) -> Result<Value> {
        let ws = self.task_workspace(&v["projectKey"])?;
        let path = v["path"].as_str().ok_or("Dosya seç.")?;
        let text = ws.read(path)?;
        let hash = eminhub_desktop::digest(text.as_bytes());
        if kind == "codeRead" {
            let file = json!({"name":path,"text":text});
            if text.len() > 32768 || file.to_string().chars().count() > 16000 {
                return Err("Dosya uzun. İlgili bölümü mesaja yapıştır.");
            }
            return Ok(json!({"name":path,"text":text,"hash":hash}));
        }
        let changed = "Dosya değişti. Yeniden seçip öneri iste.";
        if v["hash"] != hash {
            return Err(changed);
        }
        let mut next = v["to"].as_str().filter(|s| !s.trim().is_empty())
            .ok_or("Kod önerisi boş.")?.to_owned();
        if text.ends_with('\n') && !next.ends_with('\n') {
            next.push('\n');
        }
        let plan = Plan::replace(&ws, &[path], &text, &next)?;
        let preview = plan.preview();
        if preview["files"][0]["sha256"] != hash {
            return Err(changed);
        }
        self.pending = Some(plan);
        Ok(json!({"changes":preview}))
    }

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

#[test]
fn code_review_requires_unchanged_source_and_project() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("a.py");
    std::fs::write(&file, "x = 1\r\n").unwrap();
    let ws = eminhub_desktop::workspace::Workspace::new(dir.path()).unwrap();
    let key = ws.project_key().unwrap();
    let mut tools = Tools {
        workspace: Some(ws),
        selected_key: Some(key.clone()),
        ..Default::default()
    };
    let mut cmd = json!({"action":"codeRead","projectKey":key,"path":"a.py"});
    let src = tools.handle(&cmd).unwrap();
    assert_eq!(src["text"], "x = 1\r\n");
    cmd["action"] = json!("codeReview");
    cmd["hash"] = src["hash"].clone();
    cmd["to"] = json!("x = 2");
    let preview = tools.handle(&cmd).unwrap();
    assert_eq!(preview["changes"]["files"][0]["after"], "x = 2\r\n");
    assert_eq!(std::fs::read_to_string(&file).unwrap(), "x = 1\r\n");
    std::fs::write(&file, "x = 3").unwrap();
    assert!(tools.handle(&cmd).is_err());
    assert!(tools.pending.is_none());
    cmd["action"] = json!("codeRead");
    cmd["projectKey"] = json!("other");
    assert!(tools.handle(&cmd).is_err());
}
