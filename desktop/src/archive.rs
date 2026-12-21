use crate::files;
use eminhub_desktop::{
    Result, board,
    checkpoint::save_new,
    digest,
    notes::{self, Notes},
    vault,
    workspace::Workspace,
};
use serde_json::{Value, json};
use std::{fs, io::Read, path::Path};
const BAD: &str = "Studio yedeği doğrulanamadı. Kaynakları ve boyutları kontrol et.";
const MAX: u64 = 128 * 1024 * 1024;
fn read(path: &Path) -> Result<Value> {
    let mut bytes = vec![];
    fs::File::open(path)
        .and_then(|f| f.take(MAX + 1).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() as u64 > MAX {
        return Err(BAD);
    }
    if path.extension().is_some_and(|x| x == "ehbak") {
        bytes = crate::recovery::protect(&bytes, false)?
    }
    serde_json::from_slice(&bytes).map_err(|_| BAD)
}
fn check_chat(v: &Value) -> Result<()> {
    files::validate(v)?;
    if v.as_object().is_none_or(|o| o.len() != 3) || v.to_string().len() > 4194304 {
        return Err(BAD);
    }
    Ok(())
}
pub fn export(dir: &Path, db: &Path, home: &Path, v: &Value, out: &Path) -> Result<Value> {
    let encrypted = v["encrypted"] == true;
    if out
        .extension()
        .is_none_or(|x| x != if encrypted { "ehbak" } else { "json" })
    {
        return Err("Seçtiğin korumaya uygun .json veya .ehbak uzantısı gerekli.");
    }
    let mut data = json!({});
    if v["withVault"] == true {
        Workspace::new(dir)?;
        if out
            .parent()
            .ok_or(BAD)?
            .canonicalize()
            .map_err(|_| BAD)?
            .starts_with(dir.canonicalize().map_err(|_| BAD)?)
        {
            return Err("Kasa dışında bir hedef seç.");
        }
        let tmp = tempfile::tempdir().map_err(|_| BAD)?;
        let path = tmp.path().join("vault.json");
        vault::backup(dir, &path)?;
        data["vault"] = read(&path)?;
    }
    if v["withNotes"] == true {
        data["notes"] = Notes::read_only(db)?.backup()?;
    }
    if v["withBoard"] == true {
        data["board"] = board::snapshot(&home.join("StudioProjects"))?;
    }
    if v["withRecovery"] == true {
        data["recovery"] = crate::recovery::snapshot(home)?;
        data["projectDraft"] = crate::project_draft::snapshot(home)?;
    }
    if v["withChats"] == true {
        let chats = v["sessions"].as_array().ok_or(BAD)?;
        if chats.is_empty() || chats.len() > 100 {
            return Err("1–100 dolu sohbet gerekli.");
        }
        for chat in chats {
            check_chat(chat)?
        }
        data["sessions"] = json!(chats);
    }
    if v["withSettings"] == true {
        data["settings"] = json!({"dark":v["dark"]==true,"fast":v["fast"]==true})
    }
    if data == json!({}) {
        return Err("En az bir bölüm seç.");
    }
    let raw=json!({"format":"EminHub-Studio-2","sha256":digest(data.to_string().as_bytes()),"data":data}).to_string();
    if raw.len() as u64 > MAX {
        return Err(BAD);
    }
    if encrypted {
        let bytes = crate::recovery::protect(raw.as_bytes(), true)?;
        if bytes.len() as u64 > MAX {
            return Err(BAD);
        }
        save_new(out, &bytes)?
    } else {
        save_new(out, raw.as_bytes())?
    }
    Ok(json!({"archive":"Studio yedeği kaydedildi."}))
}
pub fn inspect(source: &Path) -> Result<Value> {
    let v = read(source)?;
    validate(&v)?;
    Ok(v)
}

fn validate(v: &Value) -> Result<()> {
    let data = &v["data"];
    let obj = data.as_object().ok_or(BAD)?;
    let version = v["format"].as_str().ok_or(BAD)?;
    if !matches!(version, "EminHub-Studio-1" | "EminHub-Studio-2")
        || v["sha256"] != digest(data.to_string().as_bytes())
        || obj.is_empty()
        || obj.keys().any(|k| {
            !matches!(k.as_str(), "vault" | "notes" | "sessions" | "settings")
                && !(version == "EminHub-Studio-2"
                    && matches!(k.as_str(), "board" | "recovery" | "projectDraft"))
        })
    {
        return Err(BAD);
    }
    if let Some(board) = obj.get("board") {
        board::validate_snapshot(board)?;
    }
    if let Some(recovery) = obj.get("recovery") {
        crate::recovery::validate_snapshot(recovery)?;
    }
    if let Some(draft) = obj.get("projectDraft") {
        crate::project_draft::validate_snapshot(draft)?;
    }
    if let Some(chats) = obj.get("sessions") {
        let list = chats.as_array().ok_or(BAD)?;
        if list.is_empty() || list.len() > 100 {
            return Err(BAD);
        }
        for chat in list {
            check_chat(chat)?
        }
    }
    if let Some(settings) = obj.get("settings")
        && (settings.as_object().is_none_or(|x| x.len() != 2)
            || !settings["dark"].is_boolean()
            || !settings["fast"].is_boolean())
    {
        return Err(BAD);
    }
    Ok(())
}
pub fn restore(v: &Value, parent: &Path) -> Result<Value> {
    validate(v)?;
    let dest = parent.join("EminHub-Studio-Restore");
    if dest.try_exists().map_err(|_| BAD)? {
        return Err("Geri yükleme klasörü zaten var. Farklı bir üst klasör seç.");
    }
    let stage = tempfile::tempdir_in(parent).map_err(|_| BAD)?;
    let input = tempfile::tempdir().map_err(|_| BAD)?;
    let data = v["data"].as_object().ok_or(BAD)?;
    if let Some(x) = data.get("board") {
        board::restore_snapshot(x, &stage.path().join("StudioProjects"))?;
    }
    if let Some(x) = data.get("recovery") {
        crate::recovery::restore_snapshot(x, stage.path())?;
    }
    if let Some(x) = data.get("projectDraft") {
        crate::project_draft::restore_snapshot(x, stage.path())?;
    }
    if let Some(x) = data.get("vault") {
        let p = input.path().join("vault.json");
        save_new(&p, x.to_string().as_bytes())?;
        vault::restore(&p, &stage.path().join("Vault"))?;
    }
    if let Some(x) = data.get("notes") {
        let p = input.path().join("notes.json");
        save_new(&p, x.to_string().as_bytes())?;
        notes::restore(&p, &stage.path().join("notes.sqlite3"))?;
    }
    if let Some(x) = data.get("sessions") {
        for (i, chat) in x.as_array().ok_or(BAD)?.iter().enumerate() {
            save_new(
                &stage.path().join(format!("chat-{}.json", i + 1)),
                chat.to_string().as_bytes(),
            )?;
        }
    }
    if let Some(x) = data.get("settings") {
        save_new(
            &stage.path().join("settings.json"),
            x.to_string().as_bytes(),
        )?
    }
    // Windows directory rename fails if another target directory appeared.
    fs::rename(stage.path(), &dest).map_err(|_| BAD)?;
    let _ = stage.keep();
    Ok(
        json!({"archive":format!("Yeni kopya hazır · {}",dest.display()),"settings":v["data"]["settings"]}),
    )
}
#[test]
fn unicode_archive_roundtrip_and_corruption() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let dir = root.join("vault");
    let db = root.join("db.sqlite3");
    vault::capture(
        &dir,
        &json!({"kind":"task","title":"İş","body":"Çalış","source":"","next":""}),
    )
    .unwrap();
    Notes::open(&db).unwrap().add("Işık").unwrap();
    let project = json!({"title":"Deneme","goal":"Hedef","result":"Sonuç","source":"","next":"Dene","notes":"Özel"});
    board::handle(root, &json!({"action":"save","record":project})).unwrap();
    crate::recovery::handle(
        root,
        &json!({"cmd":"remember","enabled":true,"draft":"Taslak"}),
        &mut None,
    )
    .unwrap();
    crate::project_draft::handle(root, &json!({"revision":0,"enabled":true,"draft":project}))
        .unwrap();
    let out = root.join("test.json");
    let options = json!({"withSettings":true,"withVault":true,"withNotes":true,"withBoard":true,"withRecovery":true,"withChats":true,"sessions":[{"version":1,"model":"qwen3","messages":[{"role":"user","content":"Öğren"}]}]});
    export(&dir, &db, root, &options, &out).unwrap();
    assert!(export(&dir, &db, root, &options, &out).is_err());
    let protected = root.join("secured.ehbak");
    let mut encrypted = options.clone();
    encrypted["encrypted"] = json!(true);
    export(&dir, &db, root, &encrypted, &protected).unwrap();
    let mut v = inspect(&out).unwrap();
    assert_eq!(inspect(&protected).unwrap(), v);
    restore(&v, root).unwrap();
    assert!(restore(&v, root).is_err());
    let target = root.join("EminHub-Studio-Restore");
    assert_eq!(
        board::snapshot(&target.join("StudioProjects")).unwrap(),
        v["data"]["board"]
    );
    assert_eq!(
        crate::recovery::snapshot(&target).unwrap(),
        v["data"]["recovery"]
    );
    assert_eq!(
        crate::project_draft::snapshot(&target).unwrap(),
        v["data"]["projectDraft"]
    );
    assert_eq!(
        read(&target.join("chat-1.json")).unwrap(),
        options["sessions"][0]
    );
    assert_eq!(
        Notes::read_only(&target.join("notes.sqlite3"))
            .unwrap()
            .backup()
            .unwrap(),
        v["data"]["notes"]
    );
    assert_eq!(
        vault::browse(&target.join("Vault"), "", "all").unwrap()["tasks"],
        1
    );
    v["data"]["settings"]["dark"] = json!(true);
    fs::write(&out, v.to_string()).unwrap();
    assert!(inspect(&out).is_err());
}

#[test]
fn nested_snapshots_reject_tampering_without_publishing() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let project =
        json!({"title":"Deneme","goal":"Hedef","result":"","source":"","next":"","notes":""});
    board::handle(root, &json!({"action":"save","record":project})).unwrap();
    crate::recovery::handle(
        root,
        &json!({"cmd":"remember","enabled":true,"draft":"Taslak"}),
        &mut None,
    )
    .unwrap();
    let data = json!({"board":board::snapshot(&root.join("StudioProjects")).unwrap(),
        "recovery":crate::recovery::snapshot(root).unwrap(),
        "projectDraft":crate::project_draft::snapshot(root).unwrap()});
    for key in ["board", "recovery", "projectDraft"] {
        let mut damaged = data.clone();
        if key == "board" {
            damaged["board"]["files"][0]["text"] = json!("modified");
        } else if key == "recovery" {
            damaged["recovery"]["record"]["draft"] = json!("modified");
        } else {
            damaged["projectDraft"]["state"]["revision"] = json!(999);
        }
        let archive = json!({"format":"EminHub-Studio-2","sha256":digest(damaged.to_string().as_bytes()),"data":damaged});
        assert!(restore(&archive, root).is_err());
        assert!(!root.join("EminHub-Studio-Restore").exists());
    }
}
