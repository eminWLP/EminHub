use super::Tools;
use eminhub_desktop::{Result, vault, workspace::Workspace};
use rfd::FileDialog;
use serde_json::{Value, json};
use std::path::PathBuf;

impl Tools {
    pub(super) fn handle_vault(&mut self, kind: &str, query: &str, v: &Value) -> Result<Value> {
        let project = match v.get("projectKey") {
            None | Some(Value::Null) => None,
            Some(Value::String(key))
                if matches!(kind, "vault" | "capture" | "complete" | "vaultBackup") =>
            {
                Some(self.project_dir(&crate::recovery::home()?, key)?)
            }
            _ => return Err("Bu işlem proje kasasında kullanılamaz."),
        };
        if kind == "chooseVault" {
            let Some(p) = FileDialog::new().pick_folder() else {
                return Ok(Value::Null);
            };
            Workspace::new(&p)?;
            self.vault = Some(p);
        }
        if kind == "homeVault" {
            self.vault = None;
        }
        let home =
            PathBuf::from(std::env::var_os("LOCALAPPDATA").ok_or("Yerel dizin bulunamadı.")?)
                .join("EminHub")
                .join("Vault");
        let dir = project.as_ref().or(self.vault.as_ref()).unwrap_or(&home);
        match kind {
            "bundle" => self.bundle_export(dir, v),
            "unbundle" => self.bundle_import(),
            "vaultBackup" => {
                let Some(path) = FileDialog::new()
                    .add_filter("JSON", &["json"])
                    .set_file_name("EminHub-Kasa.json")
                    .save_file()
                else {
                    return Ok(Value::Null);
                };
                Ok(json!({"backed": vault::backup(dir, &path)?}))
            }
            "vaultRestore" => {
                let Some(source) = FileDialog::new().add_filter("JSON", &["json"]).pick_file()
                else {
                    return Ok(Value::Null);
                };
                let Some(parent) = FileDialog::new()
                    .set_title("Yeni EminHub-Kasa klasörünün oluşturulacağı dizini seç")
                    .pick_folder()
                else {
                    return Ok(Value::Null);
                };
                let target = parent.join("EminHub-Kasa");
                vault::restore(&source, &target)?;
                self.vault = Some(target.clone());
                vault::browse(&target, "", "all")
            }
            _ => self.vault_entry(dir, kind, query, v),
        }
    }

    fn bundle_export(&self, dir: &std::path::Path, v: &Value) -> Result<Value> {
        let encrypted = v["encrypted"] == true;
        let (ext, name) = if encrypted {
            ("ehbak", "EminHub-Studio.ehbak")
        } else {
            ("json", "EminHub-Studio.json")
        };
        let Some(path) = FileDialog::new()
            .add_filter("Studio", &[ext])
            .set_file_name(name)
            .save_file()
        else {
            return Ok(Value::Null);
        };
        crate::archive::export(dir, &self.db_path()?, &crate::recovery::home()?, v, &path)
    }

    fn bundle_import(&self) -> Result<Value> {
        let Some(path) = FileDialog::new()
            .add_filter("Studio", &["json", "ehbak"])
            .pick_file()
        else {
            return Ok(Value::Null);
        };
        let checked = crate::archive::inspect(&path)?;
        let data = &checked["data"];
        let count = |x: &Value| x.as_array().map_or(0, Vec::len);
        let title = format!(
            "{} kasa dosyası, {} not, {} sohbet, {} proje sürümü, kurtarma {}, ayarlar {}. Yeni kopya için üst klasörü seç.",
            count(&data["vault"]["files"]),
            count(&data["notes"]["notes"]),
            count(&data["sessions"]),
            count(&data["board"]["files"]),
            if data["recovery"]["record"].is_object() {
                "var"
            } else {
                "yok"
            },
            if data["settings"].is_object() {
                "var"
            } else {
                "yok"
            }
        );
        let Some(parent) = FileDialog::new().set_title(title).pick_folder() else {
            return Ok(Value::Null);
        };
        crate::archive::restore(&checked, &parent)
    }

    fn vault_entry(
        &self,
        dir: &std::path::Path,
        kind: &str,
        query: &str,
        v: &Value,
    ) -> Result<Value> {
        let mut saved = None;
        if kind == "capture" {
            if v["kind"].as_str().is_some_and(|s| s.trim() == "decision") {
                let related = vault::related_decisions(dir, v["title"].as_str().unwrap_or(""))?;
                if !related.is_empty() {
                    let mut draft = v.clone();
                    draft
                        .as_object_mut()
                        .ok_or("Invalid draft")?
                        .remove("reviewToken");
                    let token = eminhub_desktop::digest(
                        json!([dir, draft, related]).to_string().as_bytes(),
                    );
                    if v["reviewToken"] != token {
                        return Ok(json!({"relatedDecisions": related, "reviewToken": token}));
                    }
                }
            }
            saved = Some(vault::capture(dir, v)?);
        }
        if kind == "complete" {
            vault::complete(
                dir,
                v["path"].as_str().unwrap_or(""),
                v["hash"].as_str().unwrap_or(""),
            )?;
        }
        let mut list = vault::page(
            dir,
            query,
            v["filter"].as_str().unwrap_or("all"),
            v["offset"].as_u64().unwrap_or(0) as usize,
        )?;
        list["captured"] = json!(saved);
        Ok(list)
    }
}
