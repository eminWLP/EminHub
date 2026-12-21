use super::{MAX, Workspace, allowed, safe};
use crate::{
    Result,
    search::{fold, fold_into, matched_excerpt, rank, words},
};
use serde_json::{Value, json};
use std::{
    collections::HashSet,
    fs::{self, File},
    io::Read,
    os::windows::fs::MetadataExt,
    path::Path,
};
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;

impl Workspace {
    fn visit(&self, visitor: impl FnMut(String, File, u64) -> bool) -> bool {
        self.visit_bounded(10000, visitor)
    }

    pub(super) fn visit_bounded(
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
                    children.push(path);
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
            rows.push(json!({"path": p, "bytes": len}));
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

    pub(super) fn search_bounded(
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
                    let mut row = json!({"path": path, "line": i + 1, "text": text});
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
                row.as_object_mut()
                    .ok_or("Arama sonucu geçersiz.")?
                    .remove("content");
            }
        }
        Ok((rows, limited))
    }
}
