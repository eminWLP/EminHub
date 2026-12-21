use crate::{
    Result,
    search::{fold, fold_into, matched_excerpt, rank, words},
};
use serde_json::{Value, json};
use std::{
    collections::HashSet,
    fs::{self, File},
    io::Read,
    os::windows::{
        ffi::OsStringExt,
        fs::{MetadataExt, OpenOptionsExt},
        io::AsRawHandle,
    },
    path::{Path, PathBuf},
};
use windows_sys::Win32::Storage::FileSystem::{
    BY_HANDLE_FILE_INFORMATION, FILE_ATTRIBUTE_REPARSE_POINT, FILE_FLAG_BACKUP_SEMANTICS,
    FILE_FLAG_OPEN_REPARSE_POINT, GetFileInformationByHandle, GetFinalPathNameByHandleW,
};
const DENY: &str = "Dosya erişime kapalı veya çalışma alanı dışında.";
const MAX: u64 = 1048576;
#[derive(Clone)]
pub struct Workspace(pub(crate) PathBuf);

pub(crate) fn clean(part: &str) -> bool {
    let stem = part.split('.').next().unwrap_or("").trim_end();
    !(part.is_empty()
        || part.starts_with('.')
        || part.ends_with(['.', ' '])
        || part.contains(['<', '>', ':', '"', '|', '?', '*', '~'])
        || part.chars().any(char::is_control)
        || matches!(
            part,
            "__pycache__"
                | "venv"
                | "node_modules"
                | "memory"
                | "hafiza"
                | "private"
                | "workspaces"
                | "dist"
                | "target"
                | "build"
                | "gcloud"
                | "credentials.json"
                | "application_default_credentials.json"
                | "service-account.json"
                | "secrets.json"
        )
        || part.starts_with("id_")
        || part.contains(".tfstate")
        || matches!(
            stem,
            "con" | "prn" | "aux" | "nul" | "conin$" | "conout$" | "clock$"
        )
        || ["com", "lpt"].iter().any(|p| {
            stem.strip_prefix(p)
                .is_some_and(|s| s.chars().count() == 1 && "0123456789¹²³".contains(s))
        }))
}
fn allowed(rel: &str) -> bool {
    let name = rel.to_lowercase().replace('\\', "/");
    name.len() <= 4096
        && name.split('/').all(clean)
        && !["assets/raw", "assets/files"]
            .iter()
            .any(|p| name == *p || name.starts_with(&format!("{p}/")))
}
fn text(path: &Path) -> bool {
    matches!(
        path.extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str(),
        "md" | "txt"
            | "py"
            | "json"
            | "toml"
            | "yaml"
            | "yml"
            | "cs"
            | "rs"
            | "js"
            | "ts"
            | "tsx"
            | "jsx"
            | "html"
            | "css"
            | "c"
            | "h"
            | "cpp"
            | "hpp"
            | "go"
            | "java"
            | "sql"
            | "ps1"
    )
}
pub(crate) fn safe(path: &Path) -> bool {
    path.symlink_metadata()
        .is_ok_and(|m| m.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT == 0)
}
fn validate_open_file(info: &BY_HANDLE_FILE_INFORMATION) -> Result<()> {
    use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_DIRECTORY;
    if info.nNumberOfLinks != 1
        || info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT) != 0
    {
        return Err(DENY);
    }
    Ok(())
}

pub(crate) fn checked_file(path: &Path, write: bool, limit: u64) -> Result<(File, u64)> {
    let mut options = File::options();
    if write {
        options.write(true).share_mode(0);
    }
    let file = options
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)
        .map_err(|_| DENY)?;
    let meta = file.metadata().map_err(|_| DENY)?;
    if !meta.is_file()
        || meta.len() > limit
        || meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
    {
        return Err(DENY);
    }
    let mut buf = [0u16; 512];
    let handle = file.as_raw_handle();
    // The handle stays owned by file and both output buffers live through the calls.
    let len = unsafe {
        let mut info: BY_HANDLE_FILE_INFORMATION = std::mem::zeroed();
        if GetFileInformationByHandle(handle, &mut info) == 0 {
            return Err(DENY);
        }
        validate_open_file(&info)?;
        GetFinalPathNameByHandleW(handle, buf.as_mut_ptr(), buf.len() as u32, 0) as usize
    };
    let actual = if len >= buf.len() && len <= 32768 {
        let mut long = vec![0u16; len];
        // Windows returns the required capacity including the terminator on overflow.
        let used = unsafe {
            GetFinalPathNameByHandleW(handle, long.as_mut_ptr(), long.len() as u32, 0) as usize
        };
        if used == 0 || used >= long.len() {
            return Err(DENY);
        }
        std::ffi::OsString::from_wide(&long[..used])
    } else if len > 0 && len < buf.len() {
        std::ffi::OsString::from_wide(&buf[..len])
    } else {
        return Err(DENY);
    };
    if actual != path {
        return Err(DENY);
    }
    Ok((file, meta.len()))
}
impl Workspace {
    pub fn project_key(&self) -> Result<String> {
        let dir = File::options()
            .access_mode(0)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&self.0)
            .map_err(|_| DENY)?;
        let mut info = BY_HANDLE_FILE_INFORMATION::default();
        // The directory handle stays open while Windows fills the metadata.
        if unsafe { GetFileInformationByHandle(dir.as_raw_handle(), &mut info) } == 0
            || info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || !dir.metadata().is_ok_and(|m| m.is_dir())
        {
            return Err(DENY);
        }
        let identity = format!(
            "{}:{}:{}:{}:{}",
            self.root_name(),
            info.dwVolumeSerialNumber,
            info.nFileIndexHigh,
            info.nFileIndexLow,
            dir.metadata().map_err(|_| DENY)?.creation_time()
        );
        Ok(crate::digest(identity.as_bytes()))
    }
    pub fn root_name(&self) -> String {
        self.0
            .to_string_lossy()
            .trim_start_matches(r"\\?\")
            .to_owned()
    }
    pub fn new(root: &Path) -> Result<Self> {
        if !safe(root) || !root.is_dir() {
            return Err(DENY);
        }
        let root = root.canonicalize().map_err(|_| DENY)?;
        if !root.to_string_lossy().starts_with(r"\\?\")
            || root.to_string_lossy().starts_with(r"\\?\UNC\")
        {
            return Err(DENY);
        }
        Ok(Self(root))
    }
    pub fn label(&self) -> String {
        self.0
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned()
    }
    pub(crate) fn valid_text_name(rel: &str) -> bool {
        allowed(rel) && text(Path::new(rel))
    }
    fn open(&self, rel: &str) -> Result<(File, u64)> {
        self.open_for_review(rel).map_err(|_| DENY)
    }
    fn open_for_review(&self, rel: &str) -> Result<(File, u64)> {
        if !Self::valid_text_name(rel) {
            return Err(DENY);
        }
        let mut path = self.0.clone();
        for p in rel.split(['\\', '/']) {
            path.push(p);
            let meta = path.symlink_metadata().map_err(|err| match err.kind() {
                std::io::ErrorKind::NotFound => "missing",
                _ => DENY,
            })?;
            if meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
                return Err(DENY);
            }
        }
        checked_file(&path, false, MAX)
    }
    pub(crate) fn lock_existing(&self, rel: &str) -> Result<File> {
        self.open(rel)?;
        let path = self
            .0
            .join(rel.replace('\\', "/").split('/').collect::<PathBuf>());
        Ok(checked_file(&path, true, MAX)?.0)
    }
    pub fn read(&self, rel: &str) -> Result<String> {
        self.read_for_review(rel)
            .map_err(|e| if e == "missing" { DENY } else { e })
    }
    pub(crate) fn read_for_review(&self, rel: &str) -> Result<String> {
        let mut data = String::new();
        self.open_for_review(rel)?
            .0
            .take(MAX + 1)
            .read_to_string(&mut data)
            .map_err(|_| "UTF-8 metin gerekli.")?;
        if data.len() as u64 > MAX || data.contains('\0') {
            return Err(DENY);
        }
        Ok(data)
    }
    fn visit(&self, visitor: impl FnMut(String, File, u64) -> bool) -> bool {
        self.visit_bounded(10000, visitor)
    }
    fn visit_bounded(
        &self,
        limit: usize,
        visitor: impl FnMut(String, File, u64) -> bool,
    ) -> bool {
        self.visit_with_coverage(limit, false, visitor)
    }
    pub(crate) fn visit_with_coverage(
        &self,
        limit: usize,
        report_skips: bool,
        mut visitor: impl FnMut(String, File, u64) -> bool,
    ) -> bool {
        let mut dirs = vec![self.0.clone()];
        let mut remaining = limit;
        let mut limited = false;
        while let Some(dir) = dirs.pop() {
            if remaining == 0 {
                return true;
            }
            if !safe(&dir) || dir.canonicalize().ok().as_ref() != Some(&dir) {
                limited |= report_skips;
                continue;
            }
            let Ok(items) = fs::read_dir(dir) else {
                limited |= report_skips;
                continue;
            };
            let mut items: Vec<_> = items
                .take(remaining)
                .filter_map(|e| e.map_err(|_| limited |= report_skips).ok())
                .map(|e| (e.path(), e))
                .collect();
            // Enumeration may have stopped at the cap even if this directory
            // contains exactly that many entries.
            limited |= items.len() == remaining;
            remaining -= items.len();
            items.sort_unstable_by(|a, b| a.0.cmp(&b.0));
            let mut children = Vec::new();
            for (path, entry) in items {
                let Some(rel) = path.strip_prefix(&self.0).ok().and_then(Path::to_str) else {
                    limited |= report_skips;
                    continue;
                };
                // Windows returns entry metadata with the enumeration. Still validate
                // the live directory and every opened file handle before reading.
                let Ok(meta) = entry.metadata() else {
                    limited |= report_skips;
                    continue;
                };
                if meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
                    limited |= report_skips;
                    continue;
                }
                if meta.is_dir() && allowed(rel) {
                    children.push(path)
                } else if meta.is_file() {
                    match self.open(rel) {
                        Ok((file, len)) => {
                            if !visitor(rel.to_owned(), file, len) {
                                return limited;
                            }
                        }
                        Err(_) => limited |= report_skips && Self::valid_text_name(rel),
                    }
                }
            }
            dirs.extend(children.into_iter().rev());
        }
        limited
    }
    pub fn list(&self, limit: usize) -> Vec<Value> {
        self.list_with_status(limit).0
    }
    pub fn list_with_status(&self, limit: usize) -> (Vec<Value>, bool) {
        let mut rows = vec![];
        let limit = limit.clamp(1, 1000);
        let scan_limited = self.visit(|p, _, len| {
            rows.push(json!({"path":p,"bytes":len}));
            rows.len() <= limit
        });
        let limited = scan_limited || rows.len() > limit;
        rows.truncate(limit);
        (rows, limited)
    }
    pub fn search(&self, query: &str, limit: usize, ranked: bool) -> Result<Vec<Value>> {
        Ok(self.search_with_status(query, limit, ranked)?.0)
    }
    pub fn search_with_status(
        &self,
        query: &str,
        limit: usize,
        ranked: bool,
    ) -> Result<(Vec<Value>, bool)> {
        self.search_bounded(query, limit, ranked, 64 * MAX)
    }
    fn search_bounded(
        &self,
        query: &str,
        limit: usize,
        ranked: bool,
        mut budget: u64,
    ) -> Result<(Vec<Value>, bool)> {
        if query.trim().is_empty() || query.chars().count() > 4096 {
            return Err("Geçerli bir arama metni gir.");
        }
        let needle = fold(query);
        let terms: HashSet<_> = words(&needle).collect();
        if needle.is_empty() || (ranked && terms.is_empty()) {
            return Ok((vec![], false));
        }
        let max = if ranked { 10000 } else { limit.clamp(1, 100) };
        let mut rows = Vec::new();
        let mut limited = false;
        let mut lower = String::new();
        let scan_limited = self.visit(|path, file, len| {
            if len > budget {
                limited = true;
                return false;
            }
            budget -= len;
            let mut raw = String::with_capacity(len as usize);
            if file.take(MAX + 1).read_to_string(&mut raw).is_err()
                || raw.len() as u64 > MAX
                || raw.contains('\0')
            {
                return true;
            }
            // Consume CRLF as one separator and preserve empty CR-only lines.
            let lines = raw.lines().flat_map(|line| line.split('\r'));
            for (i, line) in lines.enumerate() {
                fold_into(line, &mut lower);
                let hit = if ranked {
                    words(&lower)
                        .find(|t| terms.contains(t))
                        .map(|w| w.as_ptr() as usize - lower.as_ptr() as usize)
                } else {
                    lower.find(&needle)
                };
                if let Some(pos) = hit {
                    let text = matched_excerpt(line, &lower[..pos], 500);
                    let mut row = json!({"path":path,"line":i+1,"text":text});
                    if ranked {
                        // A clipped token can disappear or become a different word.
                        row["content"] = Value::from(line);
                    }
                    rows.push(row);
                    if rows.len() >= max {
                        limited = true;
                        return false;
                    }
                }
            }
            true
        });
        limited |= scan_limited;
        if ranked {
            let result_limit = limit.clamp(1, 20);
            limited |= rows.len() > result_limit;
            rank(query, &mut rows, "content", result_limit);
            for row in &mut rows {
                row.as_object_mut().unwrap().remove("content");
            }
        }
        Ok((rows, limited))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn ranked_full_lines() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path()).unwrap();
        for size in [380, 501, 2001, 4096] {
            let term = "z".repeat(size);
            let line = format!("{}{term} end\n{term}b", "x ".repeat(250));
            fs::write(dir.path().join("a.md"), line).unwrap();
            let rows = ws.search(&term, 20, true).unwrap();
            assert_eq!(rows.len(), 1);
            assert_eq!(rows[0]["line"], 1);
            assert!(rows[0].get("content").is_none());
            assert_eq!(rows[0]["text"].as_str().unwrap().len(), 500);
        }
    }

    #[test]
    fn ranked_result_limit() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path()).unwrap();
        for n in [19, 20, 21] {
            fs::write(dir.path().join("a.md"), "key\n".repeat(n)).unwrap();
            let (rows, limited) = ws.search_with_status("key", 20, true).unwrap();
            assert_eq!(rows.len(), n.min(20));
            assert_eq!(limited, n > 20);
        }
    }

    #[test]
    fn mixed_lines_and_sigma() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path()).unwrap();
        fs::write(dir.path().join("a.md"), "a\r\nb\nc\rΟΣ").unwrap();
        for ranked in [false, true] {
            for query in ["ΟΣ", "ος", "οσ"] {
                let rows = ws.search(query, 20, ranked).unwrap();
                assert_eq!(rows[0]["line"], 4);
            }
        }
    }

    #[test]
    fn bounded_search_reports_when_it_stops() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path()).unwrap();
        std::fs::write(dir.path().join("a.md"), "ışık ışık").unwrap();
        assert!(ws.visit_bounded(1, |_, _, _| true));
        assert!(!ws.visit_bounded(10, |_, _, _| true));
        let (rows, limited) = ws.search_bounded("ışık", 20, true, 2).unwrap();
        assert!(rows.is_empty() && limited);
        let (rows, limited) = ws.search_bounded("ışık", 1, false, 1000).unwrap();
        assert_eq!(rows.len(), 1);
        assert!(limited);
        let (rows, limited) = ws.search_bounded("ışık", 20, true, 1000).unwrap();
        assert_eq!(rows.len(), 1);
        assert!(!limited);
    }
    #[test]
    fn handle_metadata_requires_a_single_regular_file() {
        use windows_sys::Win32::Storage::FileSystem::{
            FILE_ATTRIBUTE_DIRECTORY, FILE_ATTRIBUTE_NORMAL,
        };
        for (links, attrs, accept) in [
            (1, FILE_ATTRIBUTE_NORMAL, true),
            (0, FILE_ATTRIBUTE_NORMAL, false),
            (2, FILE_ATTRIBUTE_NORMAL, false),
            (1, FILE_ATTRIBUTE_DIRECTORY, false),
            (1, FILE_ATTRIBUTE_REPARSE_POINT, false),
            (
                1,
                FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY,
                false,
            ),
        ] {
            let info = BY_HANDLE_FILE_INFORMATION {
                nNumberOfLinks: links,
                dwFileAttributes: attrs,
                ..Default::default()
            };
            assert_eq!(validate_open_file(&info).is_ok(), accept);
        }
    }
    #[test]
    fn paths() {
        for s in [
            "..\\x",
            "C:\\file",
            "a:stream",
            "assets/raw/test",
            "a/.hidden",
            "AUX.txt",
            "COM¹.py",
            "x./y",
            "user/credentials.json",
            "memORY/test",
            "hafiza/dizin.md",
            "workspaces/user",
            "folder~1/a",
        ] {
            assert!(!allowed(s), "{s}")
        }
    }
    #[test]
    fn normalized_matches_stay_in_long_excerpts() {
        let tmp = tempfile::tempdir().unwrap();
        let ws = Workspace::new(tmp.path()).unwrap();
        for prefix in ["ß", "ﬃ", "e\u{301}", "İ", "I\u{307}"] {
            let line = format!("{} IŞIK {}", prefix.repeat(900), "son ".repeat(400));
            fs::write(tmp.path().join("note.md"), line).unwrap();
            for ranked in [false, true] {
                let rows = ws.search("ışık", 4, ranked).unwrap();
                assert_eq!(rows.len(), 1, "{prefix} ranked={ranked}");
                let text = rows[0]["text"].as_str().unwrap();
                assert!(text.contains("IŞIK"), "{prefix} ranked={ranked}");
                assert!(text.chars().count() <= 500);
            }
        }
    }
    #[test]
    fn retrieval() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path();
        fs::write(
            root.join("örnek.md"),
            format!("İzmir\n{} IŞIK", "ü".repeat(800)),
        )
        .unwrap();
        fs::write(root.join("credentials.json"), "ışık").unwrap();
        let ws = Workspace::new(root).unwrap();
        assert_eq!(ws.list(100).len(), 1);
        assert!(ws.read("credentials.json").is_err());
        assert_eq!(ws.search("izmir", 4, false).unwrap().len(), 1);
        let rows = ws.search("ışık", 4, true).unwrap();
        assert_eq!(rows[0]["line"], 2);
        assert!(rows[0]["text"].as_str().unwrap().contains("IŞIK"));
    }
}

#[test]
fn long_file_names_and_turkish_search_preserve_order() {
    let temp = tempfile::tempdir().unwrap();
    let ws = Workspace::new(temp.path()).unwrap();
    let parts = vec!["segment".repeat(12); 6];
    let folder = parts.join("\\");
    let root = ws.0.join(&folder);
    std::fs::create_dir_all(&root).unwrap();
    for name in ["b.md", "a.md"] {
        std::fs::write(root.join(name), "İlk\nIŞIK\n").unwrap();
    }
    std::fs::write(root.join(".private.md"), "IŞIK").unwrap();
    let rows = ws.search("ışık", 10, false).unwrap();
    assert_eq!(rows.len(), 2);
    assert_eq!(rows[0]["line"], 2);
    assert_eq!(rows[0]["path"], format!("{folder}\\a.md"));
    assert_eq!(ws.read(&format!("{folder}\\b.md")).unwrap(), "İlk\nIŞIK\n");
}

#[test]
fn checked_handle_does_not_follow_a_later_name_replacement() {
    let temp = tempfile::tempdir().unwrap();
    let ws = Workspace::new(temp.path()).unwrap();
    let path = ws.0.join("change.txt");
    fs::write(&path, "before").unwrap();
    let (mut held, _) = checked_file(&path, false, MAX).unwrap();
    fs::rename(&path, ws.0.join("original.txt")).unwrap();
    fs::write(&path, "after").unwrap();
    let mut text = String::new();
    held.read_to_string(&mut text).unwrap();
    assert_eq!(text, "before");
    assert_eq!(ws.read("change.txt").unwrap(), "after");
}
