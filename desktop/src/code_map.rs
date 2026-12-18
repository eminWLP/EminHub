//! Bounded, lexical symbol discovery. References are candidates, not resolved calls.
use crate::{Result, workspace::Workspace};
use regex::Regex;
use serde_json::{Value, json};
use std::collections::HashSet;

pub fn discover(ws: &Workspace, query: &str) -> Result<Value> {
    if query.chars().count() > 256 {
        return Err("Arama metni en fazla 256 karakter olabilir.");
    }
    let declarations = Regex::new(
        r"^\s*(?:(?:pub(?:\([^)]*\))?|export|default|async|static|abstract|public|private|protected|final|unsafe)\s+)*(?:(?P<kind>fn|def|class|struct|enum|trait|interface|function|func|type|mod)\s+(?P<name>[\p{L}_][\p{L}\p{N}_]*))"
    ).map_err(|_| "Sembol deseni oluşturulamadı.")?;
    let words =
        Regex::new(r"[\p{L}_][\p{L}\p{N}_]*").map_err(|_| "Sembol deseni oluşturulamadı.")?;
    let imports = Regex::new(
        r#"^\s*(?:use\s+[^;]+;|(?:from\s+[\w.]+\s+import\s+.+)|(?:import\s+.+)|(?:#include\s*[<"][^>"]+[>"]))"#,
    ).map_err(|_| "İçe aktarma deseni oluşturulamadı.")?;
    let terms: HashSet<String> = words
        .find_iter(query)
        .map(|m| m.as_str().to_lowercase())
        .collect();
    let (files, mut limited) = ws.list_with_status(200);
    let mut symbols = Vec::new();
    let mut references = Vec::new();
    let mut dependencies = Vec::new();
    let mut scanned = 0;
    for file in files {
        let path = file["path"].as_str().ok_or("Geçersiz dosya yolu.")?;
        if ![
            "rs", "py", "js", "ts", "tsx", "jsx", "cs", "java", "go", "c", "cpp", "h", "hpp",
        ]
        .iter()
        .any(|ext| {
            path.rsplit('.')
                .next()
                .is_some_and(|e| e.eq_ignore_ascii_case(ext))
        }) {
            continue;
        }
        let Ok(text) = ws.read(path) else {
            limited = true;
            continue;
        };
        scanned += 1;
        for (line, content) in text.lines().enumerate() {
            if imports.is_match(content) {
                if dependencies.len() < 100 {
                    dependencies.push(json!({"path":path,"line":line+1,
                        "text":content.trim().chars().take(300).collect::<String>()}));
                } else {
                    limited = true;
                }
            }
            let declaration = declarations.captures(content);
            if declaration.is_none() && !terms.is_empty() {
                let found = words
                    .find_iter(content)
                    .find(|word| terms.contains(&word.as_str().to_lowercase()));
                if let Some(word) = found {
                    if references.len() < 100 {
                        references.push(json!({"path":path,"line":line+1,"name":word.as_str()}));
                    } else {
                        limited = true;
                    }
                }
            }
            if let Some(c) = declaration {
                if symbols.len() >= 3000 {
                    limited = true;
                    break;
                }
                let name = &c["name"];
                let score = terms
                    .iter()
                    .filter(|t| {
                        name.to_lowercase().contains(t.as_str())
                            || path.to_lowercase().contains(t.as_str())
                    })
                    .count();
                symbols.push((
                    score,
                    json!({"path":path,"line":line+1,"kind":&c["kind"],"name":name}),
                ));
            }
        }
    }
    symbols.sort_by(|a, b| {
        b.0.cmp(&a.0)
            .then_with(|| a.1["path"].as_str().cmp(&b.1["path"].as_str()))
            .then_with(|| a.1["line"].as_u64().cmp(&b.1["line"].as_u64()))
    });
    if symbols.len() > 100 {
        limited = true;
    }
    let rows: Vec<_> = symbols.into_iter().take(100).map(|(_, v)| v).collect();
    Ok(
        json!({"rows":rows,"references":references,"dependencies":dependencies,"limited":limited,"scannedFiles":scanned,
        "method":"lexical","note":"Semboller ve olası kullanımlar metin desenleriyle bulunur. Tür çözümlemesi yapılmaz."}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn symbols_are_ranked_and_queries_bounded() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::write(
            dir.path().join("sample.py"),
            "class Store:\n    pass\ndef save():\n    pass\nimport os\n",
        )
        .unwrap();
        let ws = Workspace::new(dir.path()).unwrap();
        let map = discover(&ws, "save").unwrap();
        assert_eq!(map["rows"][0]["name"], "save");
        assert_eq!(map["rows"][0]["line"], 3);
        assert_eq!(map["limited"], false);
        assert_eq!(map["dependencies"][0]["text"], "import os");
        std::fs::write(dir.path().join("usage.py"), "save()\n").unwrap();
        assert_eq!(
            discover(&ws, "save").unwrap()["references"][0]["path"],
            "usage.py"
        );
        assert!(discover(&ws, &"x".repeat(257)).is_err());
    }
}
