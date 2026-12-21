use super::{Tools, WebIntent};
use eminhub_desktop::{Result, notes::Notes, semantic, workspace::Workspace};
use rfd::FileDialog;
use serde_json::{Value, json};
use std::path::PathBuf;

pub(super) fn search_project(
    ws: &Workspace,
    vault: &std::path::Path,
    query: &str,
    ranked: bool,
) -> Result<Value> {
    if query.trim().is_empty() {
        return Err("Bir arama ifadesi gir.");
    }
    let (mut rows, limited) = ws.search_with_status(query, 20, ranked)?;
    let list = eminhub_desktop::vault::browse(vault, query, "all")?;
    let needle = eminhub_desktop::search::fold(query);
    for record in list["rows"].as_array().into_iter().flatten().take(12) {
        let body = record["body"].as_str().unwrap_or_default();
        let text = body
            .lines()
            .find(|line| eminhub_desktop::search::fold(line).contains(&needle))
            .unwrap_or(body);
        rows.push(json!({"path": format!("Proje kasası · {}", record["path"].as_str().unwrap_or_default()), "text": text}));
    }
    Ok(
        json!({"folder": ws.label(), "rows": rows, "skipped": list["skipped"], "searchLimited": limited}),
    )
}

impl Tools {
    pub(super) fn handle_web(&self, query: &str, v: &Value) -> Result<Value> {
        let port = v["port"]
            .as_u64()
            .and_then(|x| u16::try_from(x).ok())
            .filter(|p| *p >= 1024)
            .ok_or("Geçersiz bağlantı noktası.")?;
        if query.is_empty() || query.chars().count() > 512 || query.chars().any(char::is_control) {
            return Err("Geçersiz sorgu.");
        }
        let scope = self.selected_key.as_deref().unwrap_or("local");
        let target = format!("127.0.0.1:{port}/search");
        let intent = WebIntent::new(scope, &target, query);
        let start = std::time::Instant::now();
        let answer = rfd::MessageDialog::new()
            .set_title("Web araması için izin")
            .set_description(format!(
                "SearxNG sorguyu dış arama motorlarına iletebilir.\nHedef: {target}\nSorgu: {query}\nBu isteği bir kez gönder?"
            ))
            .set_buttons(rfd::MessageButtons::YesNo)
            .show();
        if answer != rfd::MessageDialogResult::Yes
            || !intent.matches(scope, &target, query, start.elapsed())
        {
            return Err("Web araması onaylanmadı veya izin süresi doldu.");
        }
        eminhub_desktop::research::web(query, port)
    }

    pub(super) fn handle_media_check(&self) -> Result<Value> {
        let ws = self
            .workspace
            .as_ref()
            .ok_or("Önce bir proje klasörü seç.")?;
        let info = eminhub_desktop::assets::verify(ws, true, None)?;
        Ok(json!({
            "preview": format!(
                "Medya envanteri · {}\n{} kayıt · {} doğrulanmış bayt · {} kayıtsız öğe\n{}",
                if info["ok"] == true { "Tutarlı" } else { "İnceleme gerekli" },
                info["assets"].as_array().map_or(0, Vec::len),
                info["verified_bytes"],
                info["unregistered"].as_array().map_or(0, Vec::len),
                serde_json::to_string_pretty(&info).unwrap_or_default()
            )
        }))
    }

    pub(super) fn handle_profile(&self, kind: &str, v: &Value) -> Result<Value> {
        if kind == "profileRead" {
            let Some(path) = FileDialog::new().add_filter("JSON", &["json"]).pick_file() else {
                return Ok(Value::Null);
            };
            let profile = eminhub_desktop::profile::load(&path)?;
            return Ok(
                json!({"selectModel": profile["model"].as_str().ok_or("Profilde model adı yok.")?}),
            );
        }
        let Some(path) = FileDialog::new()
            .set_file_name("profile.json")
            .add_filter("JSON", &["json"])
            .save_file()
        else {
            return Ok(Value::Null);
        };
        eminhub_desktop::profile::create(
            &path,
            v["model"].as_str().ok_or("Model seç.")?,
            &eminhub_desktop::model::models()?,
            false,
            false,
        )?;
        Ok(json!({"info": "Model profili kaydedildi."}))
    }

    pub(super) fn handle_code_map(&self, query: &str) -> Result<Value> {
        let ws = self.workspace.as_ref().ok_or("Önce proje klasörünü seç.")?;
        let map = eminhub_desktop::code_map::discover(ws, query)?;
        let mut rows = map["rows"]
            .as_array()
            .ok_or("Harita okunamadı.")?
            .iter()
            .map(|r| {
                json!({
                    "path": r["path"],
                    "line": r["line"],
                    "text": format!("{} {}", r["kind"].as_str().unwrap_or(""), r["name"].as_str().unwrap_or(""))
                })
            })
            .collect::<Vec<_>>();
        for r in map["references"].as_array().into_iter().flatten() {
            rows.push(json!({"path": r["path"], "line": r["line"], "text": format!("Olası kullanım: {}", r["name"].as_str().unwrap_or(""))}));
        }
        let needle = query.to_lowercase();
        for r in map["dependencies"].as_array().into_iter().flatten() {
            if query.is_empty()
                || r["text"]
                    .as_str()
                    .is_some_and(|s| s.to_lowercase().contains(&needle))
            {
                rows.push(json!({"path": r["path"], "line": r["line"], "text": r["text"]}));
            }
        }
        Ok(json!({"rows": rows, "searchLimited": map["limited"], "folder": ws.label()}))
    }

    pub(super) fn handle_workspace_search(
        &mut self,
        kind: &str,
        query: &str,
        v: &Value,
    ) -> Result<Value> {
        if kind == "folder" {
            let Some(p) = FileDialog::new().pick_folder() else {
                return Ok(Value::Null);
            };
            let selected = Workspace::new(&p)?;
            let key = selected.project_key()?;
            let (rows, limited) = selected.list_with_status(100);
            let result = json!({"folder": selected.label(), "projectKey": key, "projectPath": selected.root_name(), "rows": rows, "searchLimited": limited});
            self.selected_key = Some(key);
            self.workspace = Some(selected);
            self.pending = None;
            self.index = None;
            return Ok(result);
        }
        let ws = self.workspace.as_ref().ok_or("Önce bir klasör seç.")?;
        let name = v["embed"].as_str().unwrap_or("").trim();
        if matches!(kind, "indexBuild" | "indexRefresh" | "indexOpen") {
            let dialog = FileDialog::new().add_filter("SQLite", &["sqlite3", "db"]);
            let path = if matches!(kind, "indexBuild" | "indexRefresh") {
                dialog.set_file_name("EminHub-index.sqlite3").save_file()
            } else {
                dialog.pick_file()
            };
            let Some(path) = path else {
                return Ok(Value::Null);
            };
            let message = if matches!(kind, "indexBuild" | "indexRefresh") {
                if name.is_empty() {
                    return Err("Kurulu bir gömme modeli belirt.");
                }
                let result = if kind == "indexRefresh" {
                    semantic::refresh(
                        ws,
                        &path,
                        name,
                        self.index.as_deref().ok_or("Önce bir dizin seç.")?,
                    )?
                } else {
                    semantic::build(ws, &path, name)?
                };
                format!(
                    "{} dosya · {} parça · {} korundu · {}",
                    result["files"], result["chunks"], result["reused"], name
                )
            } else {
                "Dizin seçildi. Model ve proje ilk aramada doğrulanır.".to_string()
            };
            self.index = Some(path);
            return Ok(json!({"info": message, "index": self.index}));
        }
        if matches!(kind, "semantic" | "hybrid") {
            let path = self.index.as_ref().ok_or("Önce dizin oluştur veya seç.")?;
            let rows = semantic::query(ws, path, name, query, kind == "hybrid")?;
            return Ok(json!({"rows": rows, "folder": ws.label(), "index": path}));
        }
        if kind == "projectSearch" {
            let key = v["projectKey"].as_str().ok_or("Önce proje seç.")?;
            let vault = self.project_dir(&crate::recovery::home()?, key)?;
            return search_project(ws, &vault, query, v["ranked"] == true);
        }
        if kind == "combined" {
            return self.handle_combined_search(ws, query, v["ranked"] == true);
        }
        let (rows, limited) = if query.is_empty() {
            ws.list_with_status(100)
        } else {
            ws.search_with_status(query, 20, v["ranked"] == true)?
        };
        Ok(json!({"folder": ws.label(), "rows": rows, "searchLimited": limited}))
    }

    fn handle_combined_search(&self, ws: &Workspace, query: &str, ranked: bool) -> Result<Value> {
        if query.is_empty() {
            return Err("Bir arama ifadesi gir.");
        }
        let (mut rows, limited) = ws.search_with_status(query, 20, ranked)?;
        let db = self.db_path()?;
        if db.is_file() {
            for note in Notes::read_only(&db)?
                .find(query, ranked)?
                .into_iter()
                .take(12)
            {
                rows.push(
                    json!({"path": format!("SQLite · #{}", note["id"]), "text": note["content"]}),
                );
            }
        }
        let root = self.vault.clone().unwrap_or_else(|| {
            PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_default())
                .join("EminHub/Vault")
        });
        if root.is_dir() {
            let list = eminhub_desktop::vault::browse(&root, query, "all")?;
            for record in list["rows"].as_array().into_iter().flatten().take(12) {
                rows.push(json!({"path": format!("Kasa · {}", record["path"].as_str().unwrap_or_default()), "text": record["body"]}));
            }
        }
        Ok(json!({"folder": ws.label(), "rows": rows, "searchLimited": limited}))
    }

    pub(super) fn handle_notes(&mut self, kind: &str, query: &str, v: &Value) -> Result<Value> {
        if kind == "db" {
            let Some(p) = FileDialog::new()
                .add_filter("EminHub SQLite", &["sqlite3", "db", "sqlite"])
                .pick_file()
            else {
                return Ok(Value::Null);
            };
            Notes::read_only(&p)?.find("", false)?;
            self.database = Some(p);
        } else if kind == "default" {
            self.database = None;
        }
        let path = self.db_path()?;
        if kind == "add" {
            let text = v["text"].as_str().ok_or("Not gerekli.")?;
            if text.trim().is_empty() {
                return Err("Not gerekli.");
            }
            if self.database.is_none() {
                std::fs::create_dir_all(path.parent().ok_or("Not klasörü geçersiz.")?)
                    .map_err(|_| "Not klasörü oluşturulamadı.")?;
            } else if !path.is_file() {
                return Err("Seçilen veritabanı taşınmış.");
            }
            Notes::open(&path)?.add(text)?;
        }
        if kind == "backup" {
            let data = Notes::read_only(&path)?.backup()?;
            let Some(dest) = FileDialog::new()
                .add_filter("JSON", &["json"])
                .set_file_name("EminHub-notlar.json")
                .save_file()
            else {
                return Ok(Value::Null);
            };
            if dest.extension().and_then(|s| s.to_str()) != Some("json") {
                return Err("JSON uzantısı gerekli.");
            }
            eminhub_desktop::checkpoint::save_new(&dest, data.to_string().as_bytes())?;
            return Ok(json!({"saved": true}));
        }
        let rows = if !path.exists() && self.database.is_none() {
            vec![]
        } else {
            Notes::read_only(&path)?.find(query, v["ranked"] == true)?
        };
        Ok(json!({"database": path.to_string_lossy(), "rows": rows, "added": kind == "add"}))
    }
}
