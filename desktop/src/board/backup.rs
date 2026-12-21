use super::{BAD, encode, filename, index, parse};
use crate::{Result, checkpoint::save_new, digest, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    fs,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};

pub(super) fn backup(row: &Value) -> Result<String> {
    let body = encode(row)?;
    Ok(format!(
        "<!-- EminHub-1 {} -->\n{body}",
        digest(body.as_bytes())
    ))
}

pub(super) fn restore(data: &str) -> Result<Value> {
    let (header, body) = data.split_once('\n').ok_or(BAD)?;
    if header != format!("<!-- EminHub-1 {} -->", digest(body.as_bytes())) {
        return Err("Yedek eksik veya değiştirilmiş.");
    }
    parse(body)
}

pub(super) fn transfer(export: bool, row: &Value) -> Result<Value> {
    let picker = rfd::FileDialog::new().add_filter("EminHub Markdown", &["md"]);
    let chosen = if export {
        picker
            .set_title("Özel notlar dahil yeni bir yedek kaydet")
            .set_file_name("EminHub-Proje.md")
            .save_file()
    } else {
        picker
            .set_title("EminHub proje yedeğini taslağa al")
            .pick_file()
    };
    let Some(path) = chosen else {
        return Ok(Value::Null);
    };
    let ws = Workspace::new(path.parent().ok_or(BAD)?)?;
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .filter(|s| s.ends_with(".md") && !s.starts_with('.') && !s.starts_with("studio-"))
        .ok_or("Yeni bir .md dosya adı seç.")?;
    if export {
        let data = backup(row)?;
        save_new(&ws.0.join(name), data.as_bytes())?;
        if ws.read(name)? != data {
            return Err(BAD);
        }
        Ok(json!(true))
    } else {
        restore(&ws.read(name)?)
    }
}

// Publish only complete snapshots. Temporary directories remain outside the live journal.
pub(super) fn copy_book(source: &Path, target: &Path, restore: bool) -> Result<usize> {
    const MANIFEST: &str = "EminHub-manifest.txt";
    if target.try_exists().map_err(|_| BAD)? {
        return Err("Hedef zaten var. Mevcut defterin üzerine yazılamaz.");
    }
    let src = Workspace::new(source)?;
    let parent = Workspace::new(target.parent().ok_or(BAD)?)?;
    if parent.0.starts_with(&src.0) {
        return Err("Defter dışında bir hedef seç.");
    }
    let records = index(&src)?;
    if records.is_empty() || records.len() > 200 {
        return Err("Defter boş veya proje sınırını aşıyor.");
    }
    let temp = tempfile::Builder::new()
        .prefix("EminHub-copy-")
        .tempdir_in(&parent.0)
        .map_err(|_| BAD)?;
    let staged = Workspace::new(temp.path())?;
    let mut hashes = String::new();
    let mut count = 0usize;
    for (&id, versions) in &records {
        for &rev in versions {
            let name = filename(id, rev);
            let text = src.read(&name)?;
            parse(&text)?;
            let stamp = fs::metadata(src.0.join(&name))
                .and_then(|m| m.modified())
                .map_err(|_| BAD)?;
            let dest = staged.0.join(&name);
            save_new(&dest, text.as_bytes())?;
            fs::OpenOptions::new()
                .write(true)
                .open(&dest)
                .and_then(|f| f.set_modified(stamp))
                .map_err(|_| BAD)?;
            if staged.read(&name)? != text {
                return Err(BAD);
            }
            hashes.push_str(&format!("{name} {}\n", digest(text.as_bytes())));
            count += 1;
        }
    }
    if index(&src)? != records {
        return Err("Defter değişti. Yedeklemeyi yeniden başlat.");
    }
    let manifest = format!("EminHub 1\n{count}\n{}\n", digest(hashes.as_bytes()));
    if restore {
        if src.read(MANIFEST)? != manifest {
            return Err("Eksik veya değişmiş yedek. Defter açılmadı.");
        }
    } else {
        save_new(&staged.0.join(MANIFEST), manifest.as_bytes())?;
        if staged.read(MANIFEST)? != manifest {
            return Err(BAD);
        }
    }
    fs::rename(temp.path(), target)
        .map_err(|_| "Defter kopyası tamamlanamadı. Hedefi kontrol et.")?;
    Ok(count)
}

pub(super) fn book_dialog(root: &Path, restore: bool) -> Result<Value> {
    let dir = root.join("StudioProjects");
    let title = if restore {
        "EminHub-manifest.txt içeren yedek klasörünü seç"
    } else {
        "Özel notlar ve geçmiş dahil yeni yedek için üst klasör seç"
    };
    let Some(folder) = rfd::FileDialog::new().set_title(title).pick_folder() else {
        return Ok(Value::Null);
    };
    if restore {
        fs::create_dir_all(root).map_err(|_| BAD)?;
        let count = copy_book(&folder, &dir, true)?;
        Ok(json!({"count": count}))
    } else {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| BAD)?
            .as_millis();
        let name = format!("EminHub-{stamp}");
        let count = copy_book(&dir, &folder.join(&name), false)?;
        Ok(json!({"count": count, "folder": name}))
    }
}
