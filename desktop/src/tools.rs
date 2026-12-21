mod edit_ops;
mod handoff_ops;
mod vault_ops;
mod workspace_ops;

use eminhub_desktop::{Result, handoff, workspace::Workspace};
use serde_json::{Value, json};
use std::path::PathBuf;
#[cfg(test)]
use workspace_ops::search_project;

// A single native decision, consumed here and never serialized to the WebView.
struct WebIntent(String);
impl WebIntent {
    fn new(scope: &str, target: &str, query: &str) -> Self {
        Self(eminhub_desktop::digest(
            json!(["web", scope, target, query]).to_string().as_bytes(),
        ))
    }
    fn matches(self, scope: &str, target: &str, query: &str, age: std::time::Duration) -> bool {
        age.as_secs() < 60 && self.0 == Self::new(scope, target, query).0
    }
}

#[test]
fn web_approval_expires_and_is_bound_to_one_action() {
    let create = || WebIntent::new("A", "localhost:8888", "words");
    assert!(create().matches("A", "localhost:8888", "words", std::time::Duration::ZERO));
    assert!(!create().matches(
        "A",
        "localhost:8888",
        "words",
        std::time::Duration::from_secs(60)
    ));
    for (scope, target, query) in [
        ("B", "localhost:8888", "words"),
        ("A", "other", "words"),
        ("A", "localhost:8888", "replacement"),
    ] {
        assert!(!create().matches(scope, target, query, std::time::Duration::ZERO));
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
            Some(ws) => Ok(json!({"path": ws.root_name(), "key": self.selected_key})),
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
        let value = json!({"folder": ws.label(), "projectKey": key, "projectPath": ws.root_name()});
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
            | "vaultRestore" | "bundle" | "unbundle" => self.handle_vault(kind, query, v),
            "web" => self.handle_web(query, v),
            "mediaCheck" => self.handle_media_check(),
            "profileRead" | "profileSave" => self.handle_profile(kind, v),
            "labPlan" => handoff::lab_preview(v),
            "plan" => handoff::preview(v),
            "handoffSave" | "handoffReview" => self.handle_handoff(kind, v),
            "recoverReview" | "recoverSave" => self.handle_recover(kind),
            "editReview" | "undoReview" | "editApply" => self.handle_edit(kind, v),
            "codeRead" | "codeReview" => self.handle_code(kind, v),
            "codeMap" => self.handle_code_map(query),
            "folder" | "lookup" | "indexBuild" | "indexRefresh" | "indexOpen" | "semantic"
            | "hybrid" | "combined" | "projectSearch" => {
                self.handle_workspace_search(kind, query, v)
            }
            "db" | "default" | "notes" | "add" | "backup" => self.handle_notes(kind, query, v),
            _ => Err("Geçersiz araç."),
        }
    }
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
