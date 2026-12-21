use crate::{Result, checkpoint::save_new, digest, workspace::Workspace};
use serde_json::{Value, json};
use std::{
    fs::File,
    io::{Read, Seek, Write},
    path::Path,
};
const BAD: &str = "Önizleme geçersiz veya kaynak değişti. Tekrar incele.";
const LIMIT: usize = 1048576;
struct Change {
    path: String,
    before: String,
    after: String,
}
pub struct Plan {
    root: String,
    changes: Vec<Change>,
}
fn change(path: &str, before: String, after: String) -> Result<Change> {
    if before == after
        || after.len() > LIMIT
        || after.contains('\0')
        || before.starts_with('\u{feff}') != after.starts_with('\u{feff}')
    {
        return Err(BAD);
    }
    Ok(Change {
        path: path.to_owned(),
        before,
        after,
    })
}
fn write(file: &mut File, text: &str) -> std::io::Result<()> {
    file.rewind()?;
    file.write_all(text.as_bytes())?;
    file.set_len(text.len() as u64)?;
    file.sync_all()
}
impl Plan {
    pub fn replace(ws: &Workspace, names: &[&str], from: &str, to: &str) -> Result<Self> {
        if names.is_empty()
            || names.len() > 5
            || from.is_empty()
            || from == to
            || from.len() > 65536
            || to.len() > 65536
        {
            return Err(BAD);
        }
        let mut changes = vec![];
        for name in names {
            let before = ws.read(name)?;
            let normalize = |s: &str| {
                let s = s.replace("\r\n", "\n");
                if before.contains("\r\n") {
                    s.replace('\n', "\r\n")
                } else {
                    s
                }
            };
            let old = normalize(from);
            if before.matches(&old).count() != 1 {
                return Err("Her dosyada tek bir eşleşme gerekli.");
            }
            let after = before.replacen(&old, &normalize(to), 1);
            changes.push(change(name, before, after)?)
        }
        Ok(Self {
            root: ws.root_name(),
            changes,
        })
    }
    pub fn preview(&self) -> Value {
        let rows:Vec<_>=self.changes.iter().map(|c|json!({"path":c.path,"before":c.before,"after":c.after,"sha256":digest(c.before.as_bytes()),"updated":digest(c.after.as_bytes())})).collect();
        json!({"version":"studio-edit-1","root":self.root,"files":rows})
    }
    pub fn from_journal(ws: &Workspace, path: &Path) -> Result<Self> {
        let mut raw = Vec::new();
        if !crate::workspace::safe(path) {
            return Err(BAD);
        }
        let path = path.canonicalize().map_err(|_| BAD)?;
        crate::workspace::checked_file(&path, false, 16777216)?
            .0
            .take(16777217)
            .read_to_end(&mut raw)
            .map_err(|_| BAD)?;
        if raw.len() > 16777216 {
            return Err(BAD);
        }
        let data: Value = serde_json::from_slice(&raw).map_err(|_| BAD)?;
        let files = data["files"].as_array().ok_or(BAD)?;
        if data["version"] != "studio-edit-1"
            || data["root"] != ws.root_name()
            || files.is_empty()
            || files.len() > 5
        {
            return Err(BAD);
        }
        let mut changes = vec![];
        let mut seen = std::collections::HashSet::new();
        for row in files {
            let name = row["path"].as_str().ok_or(BAD)?;
            let original = row["before"].as_str().ok_or(BAD)?;
            let updated = row["after"].as_str().ok_or(BAD)?;
            if !Workspace::valid_text_name(name)
                || !seen.insert(name.to_lowercase().replace('\\', "/"))
                || original.len() > LIMIT
                || original.contains('\0')
                || row["sha256"] != digest(original.as_bytes())
                || row["updated"] != digest(updated.as_bytes())
            {
                return Err(BAD);
            }
            changes.push(change(name, original.to_owned(), updated.to_owned())?);
        }
        Ok(Self {
            root: ws.root_name(),
            changes,
        })
    }
    pub fn recovery_preview(&self, ws: &Workspace) -> Value {
        let rows: Vec<_> = self.changes.iter().enumerate().map(|(i,c)| {
            let status = match ws.read(&c.path) {
                Ok(s) if s==c.before => "Özgün içerik duruyor",
                Ok(s) if s==c.after => "Uygulanmış",
                Ok(_) => "Farklı veya yarım içerik",
                Err(_) => "Dosya eksik veya okunamıyor",
            };
            json!({"path":c.path,"copy":format!("{}.txt",i+1),"status":status,"before":c.before})
        }).collect();
        json!({"recoveryFiles":rows})
    }
    pub fn export_originals(&self, ws: &Workspace, parent: &Path) -> Result<std::path::PathBuf> {
        let dest = Workspace::new(parent)?;
        if ws.root_name() != self.root || dest.0.starts_with(&ws.0) {
            return Err("Kurtarma için proje dışında bir klasör seç.");
        }
        // Never use untrusted journal paths as output names.
        let folder = tempfile::Builder::new()
            .prefix("EminHub-kurtarma-")
            .tempdir_in(&dest.0)
            .map_err(|_| "Kurtarma klasörü oluşturulamadı.")?;
        let mut index = Vec::new();
        for (i, c) in self.changes.iter().enumerate() {
            let name = format!("{}.txt", i + 1);
            save_new(&folder.path().join(&name), c.before.as_bytes())?;
            index.push(json!({"copy":name,"original":c.path,"sha256":digest(c.before.as_bytes())}));
        }
        save_new(
            &folder.path().join("index.json"),
            json!(index).to_string().as_bytes(),
        )?;
        Ok(folder.keep())
    }
    pub fn undo(ws: &Workspace, path: &Path) -> Result<Self> {
        let mut changes = vec![];
        for c in Self::from_journal(ws, path)?.changes {
            let current = ws.read(&c.path)?;
            if current == c.before {
                continue;
            }
            if c.after != current {
                return Err(BAD);
            }
            changes.push(change(&c.path, current, c.before)?)
        }
        if changes.is_empty() {
            return Err("Geri alınacak değişiklik yok.");
        }
        Ok(Self {
            root: ws.root_name(),
            changes,
        })
    }
    pub fn apply(self, ws: &Workspace, journal: &Path) -> Result<usize> {
        if self.root != ws.root_name()
            || journal
                .parent()
                .ok_or(BAD)?
                .canonicalize()
                .map_err(|_| BAD)?
                .starts_with(&ws.0)
            || journal.extension().is_none_or(|x| x != "json")
        {
            return Err("Proje dışında yeni bir JSON günlüğü seç.");
        }
        let mut locks = Vec::new();
        for c in &self.changes {
            let mut f = ws.lock_existing(&c.path)?;
            let mut actual = String::new();
            std::io::Read::by_ref(&mut f)
                .take((LIMIT + 1) as u64)
                .read_to_string(&mut actual)
                .map_err(|_| BAD)?;
            if actual != c.before {
                return Err(BAD);
            }
            locks.push(f)
        }
        let data = self.preview().to_string();
        if data.len() > 16777216 {
            return Err("Günlük boyut sınırı aşıldı.");
        }
        save_new(journal, data.as_bytes())?;
        for (i, c) in self.changes.iter().enumerate() {
            if write(&mut locks[i], &c.after).is_err() {
                let mut failed = false;
                for j in (0..=i).rev() {
                    failed |= write(&mut locks[j], &self.changes[j].before).is_err()
                }
                return Err(if failed {
                    "Geri alma eksik. Günlükteki özgün metinleri kontrol et."
                } else {
                    "Yazma başarısız. Özgün içerik geri alındı."
                });
            }
        }
        Ok(locks.len())
    }
}
#[test]
fn review_then_undo() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("project");
    std::fs::create_dir(&root).unwrap();
    let ws = Workspace::new(&root).unwrap();
    let journal = d.path().join("log.json");
    let names = ["a.md", "b.txt", "c.txt", "d.txt", "e.txt"];
    let old = "\u{feff}Önce\r\nBir\r\n";
    for name in names {
        std::fs::write(root.join(name), old).unwrap()
    }
    let plan = || Plan::replace(&ws, &names, "Bir", "İki\nüç").unwrap();
    let stale = plan();
    std::fs::write(root.join("e.txt"), "external").unwrap();
    assert!(stale.apply(&ws, &journal).is_err());
    assert_eq!(ws.read("a.md").unwrap(), old);
    std::fs::write(root.join("e.txt"), old).unwrap();
    assert_eq!(plan().apply(&ws, &journal).unwrap(), 5);
    assert_eq!(ws.read("a.md").unwrap(), "\u{feff}Önce\r\nİki\r\nüç\r\n");
    Plan::undo(&ws, &journal)
        .unwrap()
        .apply(&ws, &d.path().join("undo.json"))
        .unwrap();
    for name in names {
        assert_eq!(ws.read(name).unwrap(), old)
    }
}

#[test]
fn partial_write_recovery_never_changes_project() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("proje");
    std::fs::create_dir(&root).unwrap();
    let ws = Workspace::new(&root).unwrap();
    let original = "\u{feff}İçerik\r\nÖnce";
    for path in ["a.md", "b.md", "c.md"] {
        std::fs::write(root.join(path), original).unwrap();
    }
    let journal = d.path().join("log.json");
    let plan = Plan::replace(&ws, &["a.md", "b.md", "c.md"], "Önce", "Sonra").unwrap();
    save_new(&journal, plan.preview().to_string().as_bytes()).unwrap();
    std::fs::write(root.join("a.md"), [0xc3]).unwrap();
    std::fs::write(root.join("b.md"), "external").unwrap();
    std::fs::rename(root.join("c.md"), root.join("moved.md")).unwrap();
    assert!(Plan::undo(&ws, &journal).is_err());
    let recovery = Plan::from_journal(&ws, &journal).unwrap();
    assert!(recovery.export_originals(&ws, &root).is_err());
    let dest = recovery.export_originals(&ws, d.path()).unwrap();
    for name in ["1.txt", "2.txt", "3.txt"] {
        assert_eq!(std::fs::read_to_string(dest.join(name)).unwrap(), original);
    }
    assert_eq!(std::fs::read(root.join("a.md")).unwrap(), [0xc3]);
    assert_eq!(ws.read("b.md").unwrap(), "external");
    assert!(!root.join("c.md").exists());
    assert!(dest.join("index.json").is_file());
}

#[test]
fn invalid_journal_rejected_before_recovery() {
    let d = tempfile::tempdir().unwrap();
    let ws = Workspace::new(d.path()).unwrap();
    std::fs::write(d.path().join("a.md"), "first").unwrap();
    let plan = Plan::replace(&ws, &["a.md"], "first", "second").unwrap();
    let journal = d.path().join("log.json");
    for (key, value) in [
        ("before", "fake"),
        ("after", "fake"),
        ("path", "../a.md"),
        ("path", "private/secret.txt"),
    ] {
        let mut data = plan.preview();
        data["files"][0][key] = json!(value);
        std::fs::write(&journal, data.to_string()).unwrap();
        assert!(Plan::from_journal(&ws, &journal).is_err());
    }
}
