use crate::{Result, checkpoint::save_new};
use serde_json::{Value, json};
use std::{fs, io::Read, path::Path};
const BAD: &str = "Geçersiz veya desteklenmeyen profil ayarı.";
pub fn load(path: &Path) -> Result<Value> {
    let mut bytes = Vec::new();
    fs::File::open(path)
        .and_then(|f| f.take(65537).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() > 65536 {
        return Err(BAD);
    }
    let data: Value = serde_json::from_slice(&bytes).map_err(|_| BAD)?;
    validate(&data)?;
    Ok(data)
}
fn validate(data: &Value) -> Result<()> {
    for (key, value) in data.as_object().ok_or(BAD)? {
        let valid = match key.as_str() {
            "auto_memory" | "stream" => value.is_boolean(),
            "language" => matches!(value.as_str(), Some("en" | "tr")),
            "model" | "memory_db" | "route_config" | "index_db" | "embedding_model"
            | "searx_url" | "session" | "root" => value.as_str().is_some_and(|s| {
                !s.trim().is_empty()
                    && s.chars().count() <= 4096
                    && !s.chars().any(char::is_control)
            }),
            _ => false,
        };
        if !valid {
            return Err(BAD);
        }
    }
    Ok(())
}
pub fn create(
    path: &Path,
    model: &str,
    models: &[String],
    notes: bool,
    session: bool,
) -> Result<Value> {
    let name = if model.is_empty() && models.len() == 1 {
        models[0].as_str()
    } else {
        model
    };
    let selected = models
        .iter()
        .find(|m| m.as_str() == name)
        .or_else(|| models.iter().find(|m| **m == format!("{name}:latest")))
        .ok_or("Kurulu bir model seç.")?;
    let path = std::path::absolute(path).map_err(|_| BAD)?;
    let dir = path.parent().ok_or(BAD)?;
    let mut data = json!({"model":selected,"language":"tr","stream":true});
    if notes {
        data["memory_db"] = json!(dir.join("notes.sqlite3"))
    }
    if session {
        data["session"] = json!(dir.join("chat.json"))
    }
    validate(&data)?;
    let raw = data.to_string();
    if raw.len() > 65536 {
        return Err(BAD);
    }
    fs::create_dir_all(dir).map_err(|_| BAD)?;
    save_new(&path, raw.as_bytes())?;
    Ok(data)
}
#[test]
fn profile_resolves_latest_without_selecting_first_model() {
    let d = tempfile::tempdir().unwrap();
    let p = d.path().join("profile.json");
    let models = ["other".into(), "chat:latest".into()];
    assert!(create(&p, "", &models, false, false).is_err());
    assert!(!p.exists());
    create(&p, "chat", &models, false, false).unwrap();
    assert_eq!(load(&p).unwrap()["model"], "chat:latest")
}
#[test]
fn profile_validation_and_collision() {
    let d = tempfile::tempdir().unwrap();
    let p = d.path().join("settings/profile.json");
    let models = ["local".into()];
    assert!(create(&p, "missing", &models, true, true).is_err());
    assert!(!p.parent().unwrap().exists());
    create(&p, "", &models, true, true).unwrap();
    assert!(create(&p, "local", &models, false, false).is_err());
    assert!(
        load(&p).unwrap()["session"]
            .as_str()
            .unwrap()
            .ends_with("chat.json")
    );
    assert!(validate(&json!({"unexpected":true})).is_err());
    assert!(validate(&json!({"stream":"true"})).is_err());
}
