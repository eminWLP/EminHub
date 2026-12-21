//! Regenerate from reviewed rows. Never persist excerpts or execute project content.
use crate::{Result, csp_hash, digest};
use serde_json::{Value, json};
const BAD: &str = "Üretim kaynağı geçersiz.";
const REPORT_STYLE: &str = "body{max-width:48rem;margin:5% auto;padding:1rem;color:#143450}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:16px/1.6 system-ui}";
pub const GAME: &str = include_str!("../../scripts/orbit.html");
fn cell(text: &str) -> String {
    let mut s = text.replace('"', "\"\"").replace(['\r', '\n', '\t'], " ");
    if s.trim_start().starts_with(['=', '+', '-', '@']) {
        s.insert(0, '\'')
    }
    format!("\"{s}\"")
}
pub fn outputs(s: &Value) -> Result<Value> {
    let rows = s["rows"].as_array().ok_or(BAD)?;
    if rows.is_empty() || rows.iter().any(|r| r["status"] != "current") {
        return Ok(json!([]));
    }
    let mut files = vec![];
    let mut add = |name: &str, text: &str| {
        files.push(json!({"name":name,"text":text,"hash":digest(text.as_bytes())}))
    };
    let mut report = format!(
        "KAYNAK İNCELEMESİ\n{} seçili eşleşme · tarama sınırı {}\nAlıntılar kısaltılabilir. Çelişki ve doğruluk için özgün satırları karşılaştırın.\n",
        rows.len(),
        s["limited"]
    );
    let mut csv = String::from("\u{feff}Dosya,Satır,Alıntı,SHA256\r\n");
    for r in rows {
        let p = r["path"].as_str().ok_or(BAD)?;
        let e = r["excerpt"].as_str().ok_or(BAD)?;
        let h = r["sha256"].as_str().ok_or(BAD)?;
        let n = r["line"].as_u64().ok_or(BAD)?;
        report += &format!("\n{p} · satır {n}\n{e}\nSHA-256 {h}\n");
        csv += &format!("{},{n},{},{}\r\n", cell(p), cell(e), cell(h));
    }
    match s["kind"].as_str() {
        Some("report") => {
            let safe = report
                .replace('&', "&amp;")
                .replace('<', "&lt;")
                .replace('>', "&gt;");
            let policy = csp_hash(REPORT_STYLE);
            let html = format!(
                r#"<!doctype html><html lang="tr"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src {policy}"><title>Kaynak incelemesi</title><style>{REPORT_STYLE}</style><pre>{safe}</pre></html>"#
            );
            add("inceleme.txt", &report);
            add("kanit.csv", &csv);
            add("inceleme.html", &html);
        }
        Some("code") => {
            let lines = rows
                .iter()
                .map(|r| r["line"].as_u64().map(|n| n.to_string()).ok_or(BAD))
                .collect::<Result<Vec<_>>>()?
                .join(",");
            let code = format!(
                "// Selected evidence line numbers. No project text or paths.\nfn main() {{\n    let lines: &[u64] = &[{lines}];\n    println!(\"{{}} matches, first line {{}}\", lines.len(), lines[0]);\n}}\n"
            );
            add("summary.rs", &code);
        }
        Some("game") => add("orbit.html", GAME),
        Some("movie" | "channel") => {
            add("orbit.html", GAME);
            add(
                "orbit.vtt",
                "WEBVTT\n\n00:00:00.000 --> 00:00:01.750\nÜç adımda yeşil istasyona ulaş.\n",
            );
            if s["kind"] == "channel" {
                add("kaynaklar.txt", &report);
                add(
                    "taslak.txt",
                    "Orbit · Üç hamlede hedef\n\nÜç sağ hamle ile istasyona ulaş. Her hamlede yükselen bir ton ve sağa kayan turuncu araç.\n\nGörsel ve ses: yerel Orbit şablonu. Kaynak haklarını yayın öncesi kontrol edin. Yükleme kapalı.\n",
                );
            }
        }
        _ => return Err(BAD),
    }
    Ok(Value::Array(files))
}
pub fn save(target: &std::path::Path, name: &str, bytes: &[u8]) -> Result<()> {
    if !matches!(
        name,
        "inceleme.txt"
            | "kanit.csv"
            | "inceleme.html"
            | "summary.rs"
            | "orbit.html"
            | "orbit.vtt"
            | "kaynaklar.txt"
            | "taslak.txt"
            | "orbit.webm"
    ) {
        return Err(BAD);
    }
    if target.file_name().and_then(|n| n.to_str()) != Some(name)
        || bytes.is_empty()
        || bytes.len() > 2_000_000
    {
        return Err(BAD);
    }
    use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
    use std::path::{Component, Prefix};
    use windows_sys::Win32::Storage::FileSystem::{
        FILE_ATTRIBUTE_REPARSE_POINT, FILE_FLAG_BACKUP_SEMANTICS, FILE_FLAG_OPEN_REPARSE_POINT,
        FILE_SHARE_READ, FILE_SHARE_WRITE,
    };
    if !target.is_absolute()
        || !matches!(target.components().next(),Some(Component::Prefix(p)) if matches!(p.kind(),Prefix::Disk(_)|Prefix::VerbatimDisk(_)))
        || target
            .components()
            .any(|c| matches!(c, Component::ParentDir))
    {
        return Err(BAD);
    }
    let mut pins = Vec::new();
    let parents = target.parent().ok_or(BAD)?.ancestors().collect::<Vec<_>>();
    for dir in parents.iter().rev().skip(1) {
        let handle = std::fs::File::options()
            .access_mode(0)
            .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(dir)
            .map_err(|_| BAD)?;
        let meta = handle.metadata().map_err(|_| BAD)?;
        if !meta.is_dir() || meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(BAD);
        }
        pins.push(handle);
    }
    let expected = target
        .parent()
        .ok_or(BAD)?
        .canonicalize()
        .map_err(|_| BAD)?
        .join(name);
    crate::checkpoint::save_new(&expected, bytes)?;
    use std::io::Read;
    let mut verified = vec![];
    crate::workspace::checked_file(&expected, false, bytes.len() as u64)?
        .0
        .take(bytes.len() as u64 + 1)
        .read_to_end(&mut verified)
        .map_err(|_| BAD)?;
    if verified != bytes {
        return Err(BAD);
    }
    Ok(())
}
#[test]
fn injection_and_stale() {
    let mut s = json!({"kind":"report","rows":[{"path":"x.md","line":1,"excerpt":" =CMD()","sha256":"abc","status":"current"}]});
    let v = outputs(&s).unwrap();
    assert!(v[1]["text"].as_str().unwrap().contains("' =CMD()"));
    s["rows"][0]["excerpt"] = json!("<script>alert(1)</script>");
    let html = outputs(&s).unwrap();
    assert!(html[2]["text"].as_str().unwrap().contains("&lt;script&gt;"));
    assert!(!html[2]["text"].as_str().unwrap().contains("<script>"));
    let html = html[2]["text"].as_str().unwrap();
    assert!(html.contains(&format!("style-src {}", csp_hash(REPORT_STYLE))));
    assert!(html.contains(&format!("<style>{REPORT_STYLE}</style>")));
    assert!(!html.contains("'unsafe-inline'"));
    s["rows"][0]["status"] = json!("changed");
    assert_eq!(outputs(&s).unwrap(), json!([]));
}
