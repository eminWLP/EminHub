use eminhub_desktop::{Result, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    fs,
    io::{Read, Write},
    os::windows::fs::OpenOptionsExt,
    path::{Path, PathBuf},
    ptr::{null, null_mut},
    time::{SystemTime, UNIX_EPOCH},
};
use windows_sys::Win32::{
    Foundation::LocalFree,
    Security::Cryptography::{
        CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN, CryptProtectData, CryptUnprotectData,
    },
};
const BAD: &str = "Bu Windows hesabıyla korunan veri okunamadı veya yazılamadı.";

#[test]
fn corrupt_recovery_survives_autosave_and_reset_backs_it_up() {
    use sha2::{Digest, Sha256};
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("studio-recovery.dat");
    fs::write(&path, b"recoverable original, wrong account").unwrap();
    let original = Sha256::digest(fs::read(&path).unwrap());
    let mut vault = None;
    assert!(handle(dir.path(), &json!({"cmd":"resume"}), &mut vault).is_err());
    assert!(
        handle(
            dir.path(),
            &json!({"cmd":"remember","dark":true}),
            &mut vault
        )
        .is_err()
    );
    assert_eq!(Sha256::digest(fs::read(&path).unwrap()), original);
    let backup = reset_after_confirmation(dir.path()).unwrap();
    assert_eq!(Sha256::digest(fs::read(backup).unwrap()), original);
    handle(
        dir.path(),
        &json!({"cmd":"remember","dark":true}),
        &mut vault,
    )
    .unwrap();
    assert_eq!(
        handle(dir.path(), &json!({"cmd":"resume"}), &mut vault).unwrap()["dark"],
        true
    );
}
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
fn read_record(path: &Path) -> Result<Value> {
    let mut bytes = Vec::new();
    fs::File::open(path)
        .and_then(|f| f.take(1048577).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() > 1048576 {
        return Err(BAD);
    }
    let data: Value = serde_json::from_slice(&protect(&bytes, false)?).map_err(|_| BAD)?;
    if !data.is_object() || !data["draft"].is_string() {
        return Err(BAD);
    }
    Ok(data)
}

pub fn snapshot(root: &Path) -> Result<Value> {
    let path = root.join("studio-recovery.dat");
    let record = if path.try_exists().map_err(|_| BAD)? {
        read_record(&path)?
    } else {
        Value::Null
    };
    Ok(
        json!({"version":1,"sha256":eminhub_desktop::digest(record.to_string().as_bytes()),"record":record}),
    )
}

pub fn validate_snapshot(value: &Value) -> Result<()> {
    let record = value.get("record").ok_or(BAD)?;
    if value["version"] != 1
        || value["sha256"] != eminhub_desktop::digest(record.to_string().as_bytes())
        || (!record.is_null()
            && (!record.is_object()
                || !record["draft"].is_string()
                || record["draft"]
                    .as_str()
                    .is_none_or(|s| s.encode_utf16().count() > 8192)))
        || record.to_string().len() > 1048576
    {
        return Err(BAD);
    }
    Ok(())
}

pub fn restore_snapshot(value: &Value, root: &Path) -> Result<()> {
    validate_snapshot(value)?;
    let record = &value["record"];
    if record.is_null() {
        return Ok(());
    }
    let bytes = protect(record.to_string().as_bytes(), true)?;
    let path = root.join("studio-recovery.dat");
    eminhub_desktop::checkpoint::save_new(&path, &bytes)?;
    if read_record(&path)? != *record {
        return Err(BAD);
    }
    Ok(())
}
fn write_lock(root: &Path) -> Result<fs::File> {
    fs::create_dir_all(root).map_err(|_| BAD)?;
    fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(false)
        .share_mode(0)
        .open(root.join("studio-recovery.lock"))
        .map_err(|_| BAD)
}
fn reset_after_confirmation(root: &Path) -> Result<PathBuf> {
    let _lock = write_lock(root)?;
    let path = root.join("studio-recovery.dat");
    if !path.try_exists().map_err(|_| BAD)? || read_record(&path).is_ok() {
        return Err("Sıfırlanacak okunamayan kurtarma kaydı yok.");
    }
    let stamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| BAD)?
        .as_nanos();
    let backup = root.join(format!(
        "studio-recovery.dat.corrupt.{stamp}.{}",
        std::process::id()
    ));
    if backup.try_exists().map_err(|_| BAD)? {
        return Err(BAD);
    }
    fs::rename(path, &backup).map_err(|_| "Bozuk kayıt yedeklenemedi. Sıfırlama yapılmadı.")?;
    Ok(backup)
}
pub fn confirm_reset(root: &Path) -> Result<()> {
    let approval = rfd::MessageDialog::new()
        .set_title("Kurtarma kaydını sıfırla")
        .set_description("Okunamayan kayıt yedeklenip yeni bir oturum başlatılsın mı?")
        .set_buttons(rfd::MessageButtons::YesNo)
        .show();
    if approval != rfd::MessageDialogResult::Yes {
        return Err("Sıfırlama iptal edildi.");
    }
    reset_after_confirmation(root)?;
    Ok(())
}
pub fn handle(root: &Path, v: &Value, vault: &mut Option<PathBuf>) -> Result<Value> {
    let path = root.join("studio-recovery.dat");
    if v["cmd"] == "resume" {
        if !path.try_exists().map_err(|_| BAD)? {
            return Ok(Value::Null);
        }
        let mut data = read_record(&path)?;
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
    let _lock = write_lock(root)?;
    if path.try_exists().map_err(|_| BAD)? {
        read_record(&path).map_err(|_| "Kurtarma kaydı okunamadı. Özgün kayıt korundu.")?;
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
