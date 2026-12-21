use eminhub_desktop::{Result, handoff, notes::Notes, workspace::Workspace};
use rfd::FileDialog;
use serde_json::{Value, json};
use std::path::PathBuf;

// A single native decision, consumed here and never serialized to the WebView.
struct WebIntent(String);
impl WebIntent {
    fn new(scope:&str,target:&str,query:&str)->Self {
        Self(eminhub_desktop::digest(json!(["web",scope,target,query]).to_string().as_bytes()))
    }
    fn matches(self,scope:&str,target:&str,query:&str,age:std::time::Duration)->bool{
        age.as_secs()<60 && self.0==Self::new(scope,target,query).0
    }
}
#[test]
fn web_approval_expires_and_is_bound_to_one_action(){
    let create=|| WebIntent::new("A","localhost:8888","words");
    assert!(create().matches("A","localhost:8888","words",std::time::Duration::ZERO));
    assert!(!create().matches("A","localhost:8888","words",std::time::Duration::from_secs(60)));
    for (scope,target,query) in [("B","localhost:8888","words"),("A","other","words"),("A","localhost:8888","replacement")]{
        assert!(!create().matches(scope,target,query,std::time::Duration::ZERO));
    }
}
#[derive(Default)]
pub struct Tools {
    pub(crate) vault: Option<PathBuf>,
    workspace: Option<Workspace>,
    selected_key: Option<String>,
    index: Option<PathBuf>,
    pending: Option<eminhub_desktop::edit::Plan>,
    recovery: Option<eminhub_desktop::edit::Plan>,
    database: Option<PathBuf>,
}
impl Tools {
    pub fn task_workspace(&self, key: &Value) -> Result<Workspace> {
        let ws = self.workspace.as_ref().ok_or("Önce proje seç.")?;
        if self.selected_key.as_deref() != key.as_str() || key != &ws.project_key()? {
            return Err("Proje değişti. Klasörü yeniden seç.");
        }
        Ok(ws.clone())
    }
    pub fn bookmark(&self) -> Result<Value> {
        match self.workspace.as_ref() {
            None => Ok(Value::Null),
            Some(ws) => Ok(json!({"path":ws.root_name(),"key":self.selected_key})),
        }
    }
    pub fn resume_project(&mut self, saved: &Value) -> Result<Value> {
        let changed = "Son proje taşınmış veya değişmiş. Klasörü yeniden seç.";
        if self.workspace.is_some() || saved.is_null() {
            return Ok(Value::Null);
        }
        let path = std::path::Path::new(saved["path"].as_str().ok_or(changed)?);
        if !path.is_absolute() {
            return Err(changed);
        }
        let ws = Workspace::new(path).map_err(|_| changed)?;
        let key = ws.project_key()?;
        if saved["key"] != key {
            return Err(changed);
        }
        let value = json!({"folder":ws.label(),"projectKey":key,"projectPath":ws.root_name()});
        self.selected_key = Some(key);
        self.workspace = Some(ws);
        self.index = None;
        Ok(value)
    }
    fn project_dir(&self, base: &std::path::Path, key: &str) -> Result<PathBuf> {
        let ws = self.workspace.as_ref().ok_or("Önce proje klasörünü seç.")?;
        let active = ws.project_key()?;
        if active != key {
            return Err("Proje değişti. Klasörü yeniden seç.");
        }
        Ok(base.join("Projects").join(active).join("Vault"))
    }
    fn db_path(&self) -> Result<PathBuf> {
        if let Some(p) = &self.database {
            return Ok(p.clone());
        }
        let root = std::env::var_os("LOCALAPPDATA").ok_or("Yerel dizin bulunamadı.")?;
        Ok(PathBuf::from(root).join("EminHub").join("notes.sqlite3"))
    }
    pub fn handle(&mut self, v: &Value) -> Result<Value> {
        let kind = v["action"].as_str().unwrap_or_default();
        if matches!(
            kind,
            "codeMap"
                | "lookup"
                | "indexBuild"
                | "indexRefresh"
                | "indexOpen"
                | "semantic"
                | "hybrid"
                | "combined"
                | "projectSearch"
                | "mediaCheck"
                | "handoffSave"
                | "handoffReview"
                | "editReview"
                | "undoReview"
                | "editApply"
                | "recoverReview"
                | "recoverSave"
        ) && let Some(ws) = &self.workspace
            && self.selected_key.as_ref() != Some(&ws.project_key()?)
        {
            self.pending = None;
            self.recovery = None;
            return Err("Proje klasörü değişti. Devam etmek için yeniden seç.");
        }
        if kind != "recoverSave" {
            self.recovery = None;
        }
        if kind != "editApply" {
            self.pending = None;
        }
        let query = v["query"].as_str().unwrap_or("").trim();
        match kind {
            "vault" | "capture" | "complete" | "chooseVault" | "homeVault" | "vaultBackup"
            | "vaultRestore" | "bundle" | "unbundle" => {
                use eminhub_desktop::vault;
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
                    self.vault = None
                }
                let home = PathBuf::from(
                    std::env::var_os("LOCALAPPDATA").ok_or("Yerel dizin bulunamadı.")?,
                )
                .join("EminHub")
                .join("Vault");
                let dir = project.as_ref().or(self.vault.as_ref()).unwrap_or(&home);
                if kind == "bundle" {
                    let Some(path) = FileDialog::new()
                        .add_filter(
                            "Studio",
                            &[if v["encrypted"] == true {
                                "ehbak"
                            } else {
                                "json"
                            }],
                        )
                        .set_file_name(if v["encrypted"] == true {
                            "EminHub-Studio.ehbak"
                        } else {
                            "EminHub-Studio.json"
                        })
                        .save_file()
                    else {
                        return Ok(Value::Null);
                    };
                    return crate::archive::export(dir, &self.db_path()?, v, &path);
                }
                if kind == "unbundle" {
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
                        "{} kasa dosyası, {} not, {} sohbet, ayarlar {}. Yeni kopya için üst klasörü seç.",
                        count(&data["vault"]["files"]),
                        count(&data["notes"]["notes"]),
                        count(&data["sessions"]),
                        if data["settings"].is_object() {
                            "var"
                        } else {
                            "yok"
                        }
                    );
                    let Some(parent) = FileDialog::new().set_title(title).pick_folder() else {
                        return Ok(Value::Null);
                    };
                    return crate::archive::restore(&checked, &parent);
                }
                if kind == "vaultBackup" {
                    let Some(path) = FileDialog::new()
                        .add_filter("JSON", &["json"])
                        .set_file_name("EminHub-Kasa.json")
                        .save_file()
                    else {
                        return Ok(Value::Null);
                    };
                    return Ok(json!({"backed":vault::backup(dir,&path)?}));
                }
                if kind == "vaultRestore" {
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
                    return vault::browse(&target, "", "all");
                }
                let mut saved = None;
                if kind == "capture" {
                    if v["kind"].as_str().is_some_and(|s| s.trim() == "decision") {
                        let related =
                            vault::related_decisions(dir, v["title"].as_str().unwrap_or(""))?;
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
                                return Ok(json!({"relatedDecisions":related,"reviewToken":token}));
                            }
                        }
                    }
                    saved = Some(vault::capture(dir, v)?)
                }
                if kind == "complete" {
                    vault::complete(
                        dir,
                        v["path"].as_str().unwrap_or(""),
                        v["hash"].as_str().unwrap_or(""),
                    )?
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
            "web" => {
                let port = v["port"].as_u64().and_then(|x| u16::try_from(x).ok())
                    .filter(|p| *p >= 1024).ok_or("Geçersiz bağlantı noktası.")?;
                if query.is_empty() || query.chars().count()>512 || query.chars().any(char::is_control) {
                    return Err("Geçersiz sorgu.");
                }
                let scope=self.selected_key.as_deref().unwrap_or("local");
                let target=format!("127.0.0.1:{port}/search");
                let intent = WebIntent::new(scope, &target, query);
                let start = std::time::Instant::now();
                let answer=rfd::MessageDialog::new().set_title("Web araması için izin")
                    .set_description(format!("SearxNG sorguyu dış arama motorlarına iletebilir.\nHedef: {target}\nSorgu: {query}\nBu isteği bir kez gönder?"))
                    .set_buttons(rfd::MessageButtons::YesNo).show();
                if answer!=rfd::MessageDialogResult::Yes || !intent.matches(scope,&target,query,start.elapsed()){
                    return Err("Web araması onaylanmadı veya izin süresi doldu.");
                }
                eminhub_desktop::research::web(query,port)
            }
            "mediaCheck" => {
                let ws = self
                    .workspace
                    .as_ref()
                    .ok_or("Önce bir proje klasörü seç.")?;
                let info = eminhub_desktop::assets::verify(ws, true, None)?;
                Ok(
                    json!({"preview":format!("Medya envanteri · {}\n{} kayıt · {} doğrulanmış bayt · {} kayıtsız öğe\n{}",if info["ok"]==true{"Tutarlı"}else{"İnceleme gerekli"},info["assets"].as_array().map_or(0,Vec::len),info["verified_bytes"],info["unregistered"].as_array().map_or(0,Vec::len),serde_json::to_string_pretty(&info).unwrap_or_default())}),
                )
            }
            "profileRead" => {
                let Some(path) = FileDialog::new().add_filter("JSON", &["json"]).pick_file() else {
                    return Ok(Value::Null);
                };
                let profile = eminhub_desktop::profile::load(&path)?;
                Ok(
                    json!({"selectModel":profile["model"].as_str().ok_or("Profilde model adı yok.")?}),
                )
            }
            "profileSave" => {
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
                Ok(json!({"info":"Model profili kaydedildi."}))
            }
            "labPlan" => handoff::lab_preview(v),
            "plan" => handoff::preview(v),
            "handoffSave" | "handoffReview" => {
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
            "recoverReview" | "recoverSave" => {
                let ws = self.workspace.as_ref().ok_or("Önce proje klasörünü seç.")?;
                if kind == "recoverReview" {
                    let Some(path) = FileDialog::new()
                        .add_filter("İşlem günlüğü", &["json"])
                        .pick_file()
                    else {
                        return Ok(Value::Null);
                    };
                    let plan = eminhub_desktop::edit::Plan::from_journal(ws, &path)?;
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
                Ok(json!({"info":format!("Özgün metinler kaydedildi · {}",folder.display())}))
            }
            "editReview" | "undoReview" | "editApply" => {
                use eminhub_desktop::edit::Plan;
                let ws = self.workspace.as_ref().ok_or("Önce proje klasörünü seç.")?;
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
                    return Ok(
                        json!({"info":format!("{count} dosya güncellendi. Günlük · {}",path.display())}),
                    );
                }
                self.pending = None;
                let plan = if kind == "undoReview" {
                    let Some(p) = FileDialog::new().add_filter("JSON", &["json"]).pick_file()
                    else {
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
                Ok(json!({"changes":preview}))
            }
            "codeMap" => {
                let ws = self.workspace.as_ref().ok_or("Önce proje klasörünü seç.")?;
                let map = eminhub_desktop::code_map::discover(ws, query)?;
                let mut rows = map["rows"].as_array().ok_or("Harita okunamadı.")?.iter().map(|r|
                    json!({"path":r["path"],"line":r["line"],"text":format!("{} {}",r["kind"].as_str().unwrap_or(""),r["name"].as_str().unwrap_or(""))})
                ).collect::<Vec<_>>();
                for r in map["references"].as_array().into_iter().flatten() {
                    rows.push(json!({"path":r["path"],"line":r["line"],"text":format!("Olası kullanım: {}",r["name"].as_str().unwrap_or(""))}));
                }
                for r in map["dependencies"].as_array().into_iter().flatten() {
                    if query.is_empty()
                        || r["text"]
                            .as_str()
                            .is_some_and(|s| s.to_lowercase().contains(&query.to_lowercase()))
                    {
                        rows.push(json!({"path":r["path"],"line":r["line"],"text":r["text"]}));
                    }
                }
                Ok(json!({"rows":rows,"searchLimited":map["limited"],"folder":ws.label()}))
            }
            "folder" | "lookup" | "indexBuild" | "indexRefresh" | "indexOpen" | "semantic"
            | "hybrid" | "combined" | "projectSearch" => {
                use eminhub_desktop::semantic;
                if kind == "folder" {
                    let Some(p) = FileDialog::new().pick_folder() else {
                        return Ok(Value::Null);
                    };
                    let selected = Workspace::new(&p)?;
                    let key = selected.project_key()?;
                    let (rows, limited) = selected.list_with_status(100);
                    let result = json!({"folder":selected.label(),"projectKey":key,"projectPath":selected.root_name(),"rows":rows,"searchLimited":limited});
                    self.selected_key = Some(key);
                    self.workspace = Some(selected);
                    self.pending = None;
                    self.index = None;
                    return Ok(result);
                }
                let ws = self.workspace.as_ref().ok_or("Önce bir klasör seç.")?;
                let name = v["embed"].as_str().unwrap_or("").trim();
                if kind == "indexBuild" || kind == "indexRefresh" || kind == "indexOpen" {
                    let dialog = FileDialog::new().add_filter("SQLite", &["sqlite3", "db"]);
                    let path = if kind == "indexBuild" || kind == "indexRefresh" {
                        dialog.set_file_name("EminHub-index.sqlite3").save_file()
                    } else {
                        dialog.pick_file()
                    };
                    let Some(path) = path else {
                        return Ok(Value::Null);
                    };
                    let message = if kind == "indexBuild" || kind == "indexRefresh" {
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
                    return Ok(json!({"info":message,"index":self.index}));
                }
                if matches!(kind, "semantic" | "hybrid") {
                    let path = self.index.as_ref().ok_or("Önce dizin oluştur veya seç.")?;
                    let rows = semantic::query(ws, path, name, query, kind == "hybrid")?;
                    return Ok(json!({"rows":rows,"folder":ws.label(),"index":path}));
                }
                if kind == "projectSearch" {
                    let key = v["projectKey"].as_str().ok_or("Önce proje seç.")?;
                    let vault = self.project_dir(&crate::recovery::home()?, key)?;
                    return search_project(ws, &vault, query, v["ranked"] == true);
                }
                if kind == "combined" {
                    if query.is_empty() {
                        return Err("Bir arama ifadesi gir.");
                    }
                    let (mut rows, limited) =
                        ws.search_with_status(query, 20, v["ranked"] == true)?;
                    let db = self.db_path()?;
                    if db.is_file() {
                        for note in Notes::read_only(&db)?
                            .find(query, v["ranked"] == true)?
                            .into_iter()
                            .take(12)
                        {
                            rows.push(json!({"path":format!("SQLite · #{}",note["id"]),"text":note["content"]}));
                        }
                    }
                    let root = self.vault.clone().unwrap_or_else(|| {
                        PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_default())
                            .join("EminHub/Vault")
                    });
                    if root.is_dir() {
                        let list = eminhub_desktop::vault::browse(&root, query, "all")?;
                        for record in list["rows"].as_array().into_iter().flatten().take(12) {
                            rows.push(json!({"path":format!("Kasa · {}",record["path"].as_str().unwrap_or_default()),"text":record["body"]}));
                        }
                    }
                    return Ok(json!({"folder":ws.label(),"rows":rows,"searchLimited":limited}));
                }
                let (rows, limited) = if query.is_empty() {
                    ws.list_with_status(100)
                } else {
                    ws.search_with_status(query, 20, v["ranked"] == true)?
                };
                Ok(json!({"folder":ws.label(),"rows":rows,"searchLimited":limited}))
            }
            "db" | "default" | "notes" | "add" | "backup" => {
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
                    self.database = None
                }
                let path = self.db_path()?;
                if kind == "add" {
                    let text = v["text"].as_str().ok_or("Not gerekli.")?;
                    if text.trim().is_empty() {
                        return Err("Not gerekli.");
                    }
                    if self.database.is_none() {
                        std::fs::create_dir_all(path.parent().unwrap())
                            .map_err(|_| "Not klasörü oluşturulamadı.")?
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
                    return Ok(json!({"saved":true}));
                }
                let rows = if !path.exists() && self.database.is_none() {
                    vec![]
                } else {
                    Notes::read_only(&path)?.find(query, v["ranked"] == true)?
                };
                Ok(json!({"database":path.to_string_lossy(),"rows":rows,"added":kind=="add"}))
            }
            _ => Err("Geçersiz araç."),
        }
    }
}

fn search_project(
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
        rows.push(json!({"path":format!("Proje kasası · {}",record["path"].as_str().unwrap_or_default()),"text":text}));
    }
    Ok(json!({"folder":ws.label(),"rows":rows,"skipped":list["skipped"],"searchLimited":limited}))
}

#[test]
fn same_name_projects_isolate_records_and_reject_stale_keys() {
    use eminhub_desktop::vault;
    let temp = tempfile::tempdir().unwrap();
    let first = temp.path().join("one").join("app");
    let second = temp.path().join("two").join("app");
    let base = temp.path().join("local");
    for folder in [&first, &second] {
        std::fs::create_dir_all(folder).unwrap();
    }
    let mut tools = Tools {
        workspace: Some(Workspace::new(&first).unwrap()),
        ..Default::default()
    };
    let key = tools.workspace.as_ref().unwrap().project_key().unwrap();
    tools.selected_key = Some(key.clone());
    let bookmark = tools.bookmark().unwrap();
    let mut resumed = Tools::default();
    assert_eq!(
        resumed.resume_project(&bookmark).unwrap()["projectKey"],
        key
    );
    let dir = tools.project_dir(&base, &key).unwrap();
    vault::capture(
        &dir,
        &json!({"kind":"task","title":"İlk proje","body":"Yalnız A"}),
    )
    .unwrap();
    let hits = search_project(tools.workspace.as_ref().unwrap(), &dir, "Yalnız", true).unwrap();
    assert_eq!(hits["rows"].as_array().unwrap().len(), 1);
    tools.workspace = Some(Workspace::new(&second).unwrap());
    assert!(tools.project_dir(&base, &key).is_err());
    let second_key = tools.workspace.as_ref().unwrap().project_key().unwrap();
    let other = tools.project_dir(&base, &second_key).unwrap();
    assert_ne!(dir, other);
    let hits = search_project(tools.workspace.as_ref().unwrap(), &other, "Yalnız", true).unwrap();
    assert!(hits["rows"].as_array().unwrap().is_empty());
    assert_eq!(vault::browse(&other, "", "all").unwrap()["count"], 0);
    tools.workspace = Some(Workspace::new(&first).unwrap());
    assert_eq!(
        vault::browse(&tools.project_dir(&base, &key).unwrap(), "", "open").unwrap()["tasks"],
        1
    );
    std::fs::rename(&first, temp.path().join("old")).unwrap();
    std::fs::create_dir(&first).unwrap();
    assert!(Tools::default().resume_project(&bookmark).is_err());
    assert!(resumed.handle(&json!({"action":"lookup"})).is_err());
    assert_eq!(resumed.bookmark().unwrap(), bookmark);
    assert!(tools.project_dir(&base, &key).is_err());
    assert!(
        tools
            .handle(
                &json!({"action":"capture","projectKey":key,"title":"x","body":"y","kind":"note"})
            )
            .is_err()
    );
}

#[test]
fn changed_decision_requires_fresh_review() {
    let dir = tempfile::tempdir().unwrap();
    let mut tools = Tools {
        vault: Some(dir.path().to_owned()),
        ..Default::default()
    };
    let mut req = json!({"action":"capture","kind":"decision","title":"Cache","body":"v1"});
    tools.handle(&req).unwrap();
    req["body"] = json!("v2");
    let first = tools.handle(&req).unwrap();
    assert_eq!(first["relatedDecisions"].as_array().unwrap().len(), 1);
    req["reviewToken"] = first["reviewToken"].clone();
    req["body"] = json!("v3");
    let second = tools.handle(&req).unwrap();
    assert_ne!(second["reviewToken"], first["reviewToken"]);
    req["reviewToken"] = second["reviewToken"].clone();
    assert_eq!(tools.handle(&req).unwrap()["count"], 2);
}
