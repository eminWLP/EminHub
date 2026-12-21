use crate::recovery::protect;
use eminhub_desktop::Result;
use serde_json::{Value, json};
use std::{
    fs,
    io::{Read, Write},
    os::windows::fs::OpenOptionsExt,
    path::Path,
};

const FILE: &str = "studio-project-draft.dat";
const BAD: &str = "Taslak kurtarma kullanılamıyor. Projeyi elle kaydet.";
fn load(path: &Path) -> Result<Value> {
    if !path.try_exists().map_err(|_| BAD)? {
        return Ok(json!({"enabled":false,"revision":0,"draft":null}));
    }
    let mut bytes = vec![];
    fs::File::open(path)
        .and_then(|f| f.take(131073).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() > 131072 {
        return Err(BAD);
    }
    serde_json::from_slice(&protect(&bytes, false)?).map_err(|_| BAD)
}

fn validate_state(state: &Value) -> Result<()> {
    if !state["revision"].is_u64() || !state["enabled"].is_boolean() {
        return Err(BAD);
    }
    let draft = &state["draft"];
    if !draft.is_null() {
        eminhub_desktop::board::validate_tasks(draft, true)?;
        for (k, max) in [
            ("title", 100),
            ("goal", 1000),
            ("source", 1500),
            ("next", 1000),
            ("result", 3000),
            ("notes", 5000),
        ] {
            let text = draft[k].as_str().ok_or(BAD)?;
            if text.encode_utf16().count() > max || text.contains('\0') {
                return Err(BAD);
            }
        }
        if draft.to_string().len() > 96000 {
            return Err(BAD);
        }
    }
    Ok(())
}

pub fn snapshot(root: &Path) -> Result<Value> {
    let state = load(&root.join(FILE))?;
    validate_state(&state)?;
    Ok(
        json!({"version":1,"state":state,"sha256":eminhub_desktop::digest(state.to_string().as_bytes())}),
    )
}

pub fn validate_snapshot(value: &Value) -> Result<()> {
    if value["version"] != 1
        || value["sha256"] != eminhub_desktop::digest(value["state"].to_string().as_bytes())
    {
        return Err(BAD);
    }
    validate_state(&value["state"])
}

pub fn restore_snapshot(value: &Value, root: &Path) -> Result<()> {
    validate_snapshot(value)?;
    let bytes = protect(value["state"].to_string().as_bytes(), true)?;
    eminhub_desktop::checkpoint::save_new(&root.join(FILE), &bytes)
}

pub fn handle(root: &Path, cmd: &Value) -> Result<Value> {
    let path = root.join(FILE);
    if cmd.get("revision").is_none() {
        return load(&path);
    }
    fs::create_dir_all(root).map_err(|_| BAD)?;
    // Serialize the revision check and atomic replacement across Studio windows.
    let _lock = fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(false)
        .share_mode(0)
        .open(root.join("studio-project-draft.lock"))
        .map_err(|_| BAD)?;
    let previous = load(&path)?;
    if cmd["revision"] != previous["revision"] {
        return Err("Taslak başka pencerede değişti. Elle kaydet ve yeniden aç.");
    }
    let revision = previous["revision"]
        .as_u64()
        .and_then(|n| n.checked_add(1))
        .ok_or(BAD)?;
    let enabled = cmd["enabled"].as_bool().ok_or(BAD)?;
    let draft = if enabled { &cmd["draft"] } else { &Value::Null };
    let state = json!({"revision":revision,"enabled":enabled,"draft":draft});
    validate_state(&state)?;
    let bytes = protect(state.to_string().as_bytes(), true)?;
    let mut tmp = tempfile::NamedTempFile::new_in(root).map_err(|_| BAD)?;
    tmp.write_all(&bytes)
        .and_then(|_| tmp.as_file().sync_all())
        .map_err(|_| BAD)?;
    tmp.persist(path).map_err(|_| BAD)?;
    Ok(json!({"revision":revision,"enabled":enabled}))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn child_exit_after_durable_write() {
        const KEY: &str = "EMINHUB_TEST_DRAFT_ROOT";
        if std::env::var_os(KEY).is_some() && std::env::args().any(|a| a == "--exact") {
            let path = std::env::temp_dir().join(std::env::var(KEY).unwrap());
            assert!(
                path.file_name()
                    .unwrap()
                    .to_string_lossy()
                    .starts_with("eh-draft-test-")
            );
            assert_eq!(path.parent(), Some(std::env::temp_dir().as_path()));
            let row = json!({"title":"Kesinti","notes":"test","result":"","next":"","source":"","goal":""});
            handle(&path, &json!({"revision":0,"enabled":true,"draft":row})).unwrap();
            std::process::exit(42);
        }
        let dir = tempfile::Builder::new()
            .prefix("eh-draft-test-")
            .tempdir()
            .unwrap();
        let code = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "project_draft::tests::child_exit_after_durable_write",
            ])
            .env(KEY, dir.path().file_name().unwrap())
            .status()
            .unwrap();
        assert_eq!(code.code(), Some(42));
        assert_eq!(
            load(&dir.path().join(FILE)).unwrap()["draft"]["title"],
            "Kesinti"
        );
    }
    #[test]
    fn unfinished_task_can_be_recovered_before_adding_evidence() {
        let temp = tempfile::tempdir().unwrap();
        let row = json!({"title":"Draft","result":"","goal":"","next":"","notes":"","source":"","tasks":[{"name":"test","state":"done","proof":""}]});
        handle(
            temp.path(),
            &json!({"revision":0,"enabled":true,"draft":row}),
        )
        .unwrap();
        assert_eq!(load(&temp.path().join(FILE)).unwrap()["draft"], row);
    }
    #[test]
    fn opt_in_reopen_conflict_and_disable() {
        let d = tempfile::tempdir().unwrap();
        let root = d.path();
        let load = || handle(root, &json!({})).unwrap();
        assert_eq!(load()["enabled"], false);
        assert!(!root.join(FILE).exists());
        let row = json!({"title":"","notes":"gizli-deneme","result":"","next":"","source":"","goal":" test "});
        let cmd = json!({"revision":0,"enabled":true,"draft":row});
        handle(root, &cmd).unwrap();
        assert!(
            !String::from_utf8_lossy(&fs::read(root.join(FILE)).unwrap()).contains("gizli-deneme")
        );
        assert_eq!(load()["draft"], row);
        assert!(handle(root, &cmd).is_err());
        assert!(
            handle(
                root,
                &json!({"revision":1,"enabled":true,"draft":{"title":42}})
            )
            .is_err()
        );
        handle(root, &json!({"revision":1,"enabled":false,"draft":row})).unwrap();
        assert_eq!(load()["draft"], Value::Null);
        assert_eq!(load()["enabled"], false);
        fs::write(root.join(FILE), b"invalid").unwrap();
        assert!(handle(root, &cmd).is_err());
    }
}
