use crate::{model, recovery::protect};
use eminhub_desktop::{Result, checkpoint::save_new};
use rfd::FileDialog;
use serde_json::{Value, json};
use std::{fs::File, io::Read, path::Path};

const MAX: usize = 16 * 1024 * 1024;
const BAD: &str = "Sohbet arşivi bozuk veya sürümü desteklenmiyor.";
const LARGE: &str = "Arşiv sınırı 100 sohbet ve 16 MB.";
const MAGIC: &[u8] = b"EminHub.Chats.1\n";

fn validate(data: &Value) -> Result<()> {
    let rows = data["chats"].as_array().ok_or(BAD)?;
    if rows.len() > 100 {
        return Err(LARGE);
    }
    let fields = data.as_object().ok_or(BAD)?.len();
    match data["version"].as_u64() {
        Some(1) if fields == 3 => (),
        Some(2)
            if fields == 4
                && data["scope"].as_str().is_some_and(|id| {
                    id.len() == 64 && id.bytes().all(|c| c.is_ascii_hexdigit())
                }) => {}
        _ => return Err(BAD),
    }
    if data["active"]
        .as_u64()
        .is_none_or(|i| i >= rows.len() as u64)
    {
        return Err(BAD);
    }
    for row in rows {
        let draft = row["draft"].as_str().ok_or(BAD)?;
        let name = row["model"].as_str().ok_or(BAD)?;
        if row.as_object().is_none_or(|m| m.len() != 3)
            || name.len() > 256
            || name.chars().any(char::is_control)
            || draft.encode_utf16().count() > 8192
            || !model::valid(&row["messages"])
            || (draft.is_empty() && row["messages"].as_array().is_none_or(|m| m.is_empty()))
        {
            return Err(BAD);
        }
    }
    Ok(())
}
fn write(path: &Path, data: &Value) -> Result<()> {
    validate(data)?;
    let raw = serde_json::to_vec(data).map_err(|_| BAD)?;
    if raw.len() > MAX {
        return Err(LARGE);
    }
    let mut bytes = MAGIC.to_vec();
    bytes.extend(protect(&raw, true)?);
    if bytes.len() > MAX + 65536 {
        return Err(LARGE);
    }
    save_new(path, &bytes)
}
fn read(path: &Path) -> Result<Value> {
    if !path.is_file() {
        return Err(BAD);
    }
    let mut bytes = Vec::new();
    File::open(path)
        .and_then(|f| f.take((MAX + 65537) as u64).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() > MAX + 65536 {
        return Err(LARGE);
    }
    let raw = protect(bytes.strip_prefix(MAGIC).ok_or(BAD)?, false)?;
    if raw.len() > MAX {
        return Err(LARGE);
    }
    let data = serde_json::from_slice(&raw).map_err(|_| BAD)?;
    validate(&data)?;
    Ok(data)
}
pub fn handle(cmd: &Value) -> Result<Value> {
    let dialog = FileDialog::new().add_filter("EminHub sohbet arşivi", &["ehchat"]);
    if cmd["cmd"] == "loadChats" {
        let Some(path) = dialog.pick_file() else {
            return Ok(Value::Null);
        };
        return Ok(json!({"type":"chatArchive","data":read(&path)?}));
    }
    let Some(path) = dialog.set_file_name("EminHub.ehchat").save_file() else {
        return Ok(Value::Null);
    };
    if path.extension().and_then(|e| e.to_str()) != Some("ehchat") {
        return Err("Dosya uzantısı .ehchat olmalı.");
    }
    write(&path, &cmd["data"])?;
    let count = cmd["data"]["chats"].as_array().ok_or(BAD)?.len();
    Ok(json!({"type":"chatSaved","count":count}))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn example() -> Value {
        json!({"version":1,"active":1,"chats":[{"model":"qwen3:8b","draft":"","messages":[{"role":"user","content":"gizli metin"}]},{"model":"","draft":"İkinci çalışma","messages":[]}]})
    }
    #[test]
    fn protected_roundtrip_and_collision() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("test.ehchat");
        write(&path, &example()).unwrap();
        assert!(write(&path, &example()).is_err());
        assert_eq!(read(&path).unwrap(), example());
        let mut bytes = std::fs::read(&path).unwrap();
        assert!(!bytes.windows(11).any(|w| w == b"gizli metin"));
        *bytes.last_mut().unwrap() ^= 1;
        std::fs::write(&path, bytes).unwrap();
        assert!(read(&path).is_err());
    }
    #[test]
    fn project_archive_requires_a_valid_scope() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("project.ehchat");
        let mut data = example();
        data["version"] = json!(2);
        for id in ["", "../project", &"x".repeat(64)] {
            data["scope"] = json!(id);
            assert!(validate(&data).is_err());
        }
        data["scope"] = json!("a".repeat(64));
        write(&file, &data).unwrap();
        assert_eq!(read(&file).unwrap(), data);
        data["version"] = json!(1);
        assert!(validate(&data).is_err());
    }
    #[test]
    fn rejects_invalid_archives() {
        for (key, value) in [
            ("version", json!(2)),
            ("active", json!(2)),
            ("chats", json!([])),
            ("chats", json!(vec![example()["chats"][0].clone(); 101])),
        ] {
            let mut v = example();
            v[key] = value;
            assert!(validate(&v).is_err())
        }
        for (key, value) in [
            ("file", json!("secret")),
            ("draft", json!("a".repeat(8193))),
            ("messages", json!([{"role":"system","content":"x"}])),
        ] {
            let mut v = example();
            v["chats"][1][key] = value;
            assert!(validate(&v).is_err())
        }
    }
}
