use eminhub_desktop::{Result, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    fs,
    io::{Read, Write},
    path::{Path, PathBuf},
    ptr::{null, null_mut},
};
use windows_sys::Win32::{
    Foundation::LocalFree,
    Security::Cryptography::{
        CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN, CryptProtectData, CryptUnprotectData,
    },
};
const BAD: &str = "Bu Windows hesabıyla korunan veri okunamadı veya yazılamadı.";
pub fn protect(data: &[u8], encrypt: bool) -> Result<Vec<u8>> {
    if data.is_empty() || data.len() > 128 * 1024 * 1024 {
        return Err(BAD);
    }
    let input = CRYPT_INTEGER_BLOB {
        cbData: data.len() as u32,
        pbData: data.as_ptr().cast_mut(),
    };
    let mut output = CRYPT_INTEGER_BLOB::default();
    // DPAPI borrows the input until return and allocates the output with LocalAlloc.
    unsafe {
        let ok = if encrypt {
            CryptProtectData(
                &input,
                null(),
                null(),
                null(),
                null(),
                CRYPTPROTECT_UI_FORBIDDEN,
                &mut output,
            )
        } else {
            CryptUnprotectData(
                &input,
                null_mut(),
                null(),
                null(),
                null(),
                CRYPTPROTECT_UI_FORBIDDEN,
                &mut output,
            )
        };
        if ok == 0 || output.pbData.is_null() {
            return Err(BAD);
        }
        let value = std::slice::from_raw_parts(output.pbData, output.cbData as usize).to_vec();
        LocalFree(output.pbData.cast());
        Ok(value)
    }
}
pub fn home() -> Result<PathBuf> {
    Ok(PathBuf::from(std::env::var_os("LOCALAPPDATA").ok_or(BAD)?).join("EminHub"))
}
pub fn handle(root: &Path, v: &Value, vault: &mut Option<PathBuf>) -> Result<Value> {
    let path = root.join("studio-recovery.dat");
    if v["cmd"] == "resume" {
        if !path.try_exists().map_err(|_| BAD)? {
            return Ok(Value::Null);
        }
        let mut bytes = Vec::new();
        fs::File::open(path)
            .and_then(|f| f.take(1048577).read_to_end(&mut bytes))
            .map_err(|_| BAD)?;
        if bytes.len() > 1048576 {
            return Err(BAD);
        }
        let mut data: Value = serde_json::from_slice(&protect(&bytes, false)?).map_err(|_| BAD)?;
        if !data.is_object() || !data["draft"].is_string() {
            return Err(BAD);
        }
        if data["remember"] == true
            && let Some(name) = data["vault"].as_str()
        {
            let dir = PathBuf::from(name);
            if Workspace::new(&dir).is_ok() {
                *vault = Some(dir)
            } else {
                data["remember"] = json!(false);
                data["warning"] = json!("Önceki kasa açılamadı. Kasa klasörünü yeniden seç.");
            }
        }
        return Ok(data);
    }
    if v["cmd"] != "remember" {
        return Err(BAD);
    }
    let enabled = v["enabled"] == true;
    let remember = v["remember"] == true;
    let draft = if enabled {
        v["draft"].as_str().unwrap_or_default()
    } else {
        ""
    };
    if draft.encode_utf16().count() > 8192 {
        return Err("Taslak 8192 karakteri aşıyor.");
    }
    let remember_project = v["rememberProject"] == true;
    let draft_scope = if enabled && !draft.is_empty() {
        v["draftScope"].as_str().unwrap_or("")
    } else {
        ""
    };
    if !draft_scope.is_empty()
        && (draft_scope.len() != 64 || !draft_scope.bytes().all(|b| b.is_ascii_hexdigit()))
    {
        return Err(BAD);
    }
    let data = json!({"enabled":enabled,"draft":draft,"remember":remember,"vault":if remember{vault.clone()}else{None},"dark":v["dark"]==true,"fast":v["fast"]==true,
        "draftScope":draft_scope,"rememberProject":remember_project,"project":if remember_project {v["project"].clone()} else {Value::Null}});
    fs::create_dir_all(root).map_err(|_| BAD)?;
    let mut tmp = tempfile::NamedTempFile::new_in(root).map_err(|_| BAD)?;
    let bytes = protect(data.to_string().as_bytes(), true)?;
    tmp.write_all(&bytes)
        .and_then(|_| tmp.as_file().sync_all())
        .map_err(|_| BAD)?;
    tmp.persist(path).map_err(|_| BAD)?;
    Ok(Value::Null)
}
#[test]
fn recovered_drafts_fit_the_chat_archive() {
    let dir = tempfile::tempdir().unwrap();
    let mut vault = None;
    let draft = "🎥".repeat(4096);
    let mut command = json!({"cmd":"remember","enabled":true,"draft":draft});
    handle(dir.path(), &command, &mut vault).unwrap();
    command["draft"] = json!(format!("{draft}ş"));
    assert!(handle(dir.path(), &command, &mut vault).is_err());
    let saved = handle(dir.path(), &json!({"cmd":"resume"}), &mut vault).unwrap();
    assert_eq!(saved["draft"], draft);
}

#[test]
fn opt_in_and_clear() {
    let d = tempfile::tempdir().unwrap();
    let mut vault = None;
    let load = json!({"cmd":"resume"});
    assert_eq!(handle(d.path(), &load, &mut vault).unwrap(), Value::Null);
    for enabled in [true, false] {
        handle(
            d.path(),
            &json!({"cmd":"remember","enabled":enabled,"draft":"Çalışma"}),
            &mut vault,
        )
        .unwrap();
        let data = handle(d.path(), &load, &mut vault).unwrap();
        assert_eq!(data["draft"], if enabled { "Çalışma" } else { "" });
    }
    assert!(protect(b"not a protected record", false).is_err());
}

#[test]
fn unavailable_vault_does_not_hide_draft() {
    let dir = tempfile::tempdir().unwrap();
    let mut vault = Some(dir.path().join("missing"));
    handle(
        dir.path(),
        &json!({"cmd":"remember","remember":true,"enabled":true,"draft":"Geri geldi"}),
        &mut vault,
    )
    .unwrap();
    let mut selected = None;
    let value = handle(dir.path(), &json!({"cmd":"resume"}), &mut selected).unwrap();
    assert!(selected.is_none());
    assert_eq!(value["draft"], "Geri geldi");
    assert_eq!(value["remember"], false);
    assert!(value["warning"].is_string());
}

#[test]
fn forgetting_a_project_removes_its_path() {
    let dir = tempfile::tempdir().unwrap();
    let mut vault = None;
    for remember in [true, false] {
        let command = json!({"cmd":"remember","rememberProject":remember,"project":{"path":"private","key":"test"}});
        handle(dir.path(), &command, &mut vault).unwrap();
        let value = handle(dir.path(), &json!({"cmd":"resume"}), &mut vault).unwrap();
        assert_eq!(value["rememberProject"], remember);
        assert_eq!(value["project"].is_null(), !remember);
        if !remember {
            assert!(!value.to_string().contains("private"));
        }
    }
}
