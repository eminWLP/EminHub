use crate::Result;
use regex::Regex;
use serde_json::{Value, json};
use std::sync::LazyLock;
static SECRET: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"(?im)-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b|\b(?:[a-z0-9]+[_-])*(?:api[_-]?key|password|token|secret|parola|şifre)["']?\s*[:=]\s*["']?[^\s"']{8,}|\b(?:authorization\s*:\s*)?bearer\s+[a-z0-9._~+/-]{8,}"#).unwrap()
});
pub fn lab_preview(v: &Value) -> Result<Value> {
    let id = v["workspace_id"].as_str().ok_or(INVALID)?;
    if id.is_empty()
        || id.len() > 64
        || !id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
        || SECRET.is_match(id)
    {
        return Err("LAB çalışma alanı kimliğini kontrol et.");
    }
    let mut task = v.clone();
    task["shareable"] = json!(false);
    let local = preview(&task)?;
    let args = json!({"workspace_id":id,"prompt":local["preview"]});
    Ok(json!({"agent":"lab","preview":serde_json::to_string_pretty(&args).map_err(|_| INVALID)?}))
}

#[test]
fn lab_preview_only_exports_bounded_arguments() {
    let mut v = json!({"workspace_id":"demo-1","goal":"Review","paths":["private.txt"],"codex":"available","shareable":true});
    let result = lab_preview(&v).unwrap();
    let args: Value = serde_json::from_str(result["preview"].as_str().unwrap()).unwrap();
    assert_eq!(args.as_object().unwrap().len(), 2);
    assert!(!args.to_string().contains("private.txt"));
    v["goal"] = json!("token=123456789");
    assert!(lab_preview(&v).is_err());
    v["workspace_id"] = json!("../other");
    v["goal"] = json!("Review");
    assert!(lab_preview(&v).is_err());
}
pub fn preview(v: &Value) -> Result<Value> {
    let goal = v["goal"].as_str().unwrap_or("").trim();
    if goal.is_empty() || goal.chars().count() > 4000 || SECRET.is_match(goal) {
        return Err("Görevi ve olası gizli bilgileri kontrol et.");
    }
    let kind = v
        .get("kind")
        .map_or(Some("local"), Value::as_str)
        .ok_or("Görev türü geçersiz.")?;
    let mut details = String::new();
    let mut size = goal.chars().count();
    for (key, label) in [
        ("done", "Doğrulanan işler"),
        ("remaining", "Kalan iş"),
        ("check", "Kabul testi"),
    ] {
        if let Some(field) = v.get(key) {
            let s = field.as_str().ok_or("Geçersiz alan.")?.trim();
            size += s.chars().count();
            if size > 4000 || SECRET.is_match(s) {
                return Err("Uzunluk veya gizli bilgi kontrolü başarısız.");
            }
            if !s.is_empty() {
                details.push_str(&format!("\n\n## {label}\n{s}"))
            }
        }
    }
    if !matches!(
        kind,
        "local" | "mechanical" | "code" | "review" | "research" | "design"
    ) {
        return Err("Görev türü geçersiz.");
    }
    for agent in ["codex", "antigravity", "opencode"] {
        if v.get(agent).is_some_and(|s| {
            !matches!(
                s.as_str(),
                Some("available" | "unknown" | "low" | "exhausted")
            )
        }) {
            return Err("Kota geçersiz.");
        }
    }
    let preferred = v.get("preferred").map_or(Some("auto"), Value::as_str);
    if !matches!(
        preferred,
        Some("auto" | "codex" | "antigravity" | "opencode")
    ) {
        return Err("Ajan geçersiz.");
    }
    let goal = format!("{goal}{details}");
    let order = if preferred == Some("opencode") {
        ["opencode", "codex", "antigravity"]
    } else if preferred == Some("codex")
        || (preferred == Some("auto") && matches!(kind, "code" | "review"))
    {
        ["codex", "antigravity", "opencode"]
    } else {
        ["antigravity", "codex", "opencode"]
    };
    for flag in ["shareable", "urgent"] {
        if v.get(flag).is_some_and(|value| !value.is_boolean()) {
            return Err("Paylaşım ve aciliyet alanlarını kontrol et.");
        }
    }
    let agent = if kind == "mechanical" {
        "tools"
    } else if v["shareable"] != true || !matches!(kind, "code" | "review" | "research" | "design") {
        "local"
    } else {
        ["available", "low"]
            .into_iter()
            .filter(|&s| s == "available" || v["urgent"] == true)
            .find_map(|s| order.into_iter().find(|&a| v[a] == s))
            .unwrap_or("wait")
    };
    let reason = match agent {
        "local" => "Görev yerel kalacak. Dış paylaşım için öneri yapılmadı.",
        "tools" => "Tekrarlı işlem için yerel araçlar uygun.",
        "wait" => "Bildirilen kotalarla uygun ajan bulunamadı. Yerel hazırlığa devam edebilirsin.",
        _ if v[agent] == "low" => "Acil iş seçildiği için düşük kota kullanımı önerildi.",
        _ => {
            "Elle bildirilen ücretsiz kota uygun. Göndermeden önce metni ve erişim izinlerini incele."
        }
    };
    Ok(
        json!({"agent":agent,"reason":reason,"preview":format!("Öneri — {agent}\n{reason}\nYalnızca yerel önizleme. Gönderim yapılmadı.\n\n# Görev\n{goal}\n\nÖnce mevcut durumu doğrula. Yalnız atanmış kapsamda çalış. Ücretli hizmet kullanma. Onaysız silme, gönderim veya yayınlama yapma. Değişiklikleri, testleri ve açık işleri belirt.")}),
    )
}
#[test]
fn opencode_requires_valid_quota_and_explicit_sharing() {
    let mut task = json!({"goal":"Review","kind":"review","preferred":"opencode","opencode":"available","codex":"available"});
    assert_eq!(preview(&task).unwrap()["agent"], "local");
    task["kind"] = json!(42);
    assert!(preview(&task).is_err());
    task["kind"] = json!("review");
    task["shareable"] = json!(true);
    assert_eq!(preview(&task).unwrap()["agent"], "opencode");
    task["opencode"] = json!("low");
    assert_eq!(preview(&task).unwrap()["agent"], "codex");
    task["codex"] = json!("exhausted");
    assert_eq!(preview(&task).unwrap()["agent"], "wait");
    task["urgent"] = json!(true);
    assert_eq!(preview(&task).unwrap()["agent"], "opencode");
    task["urgent"] = json!("true");
    assert!(preview(&task).is_err());
    task["urgent"] = json!(false);
    task["opencode"] = json!("invalid");
    assert!(preview(&task).is_err());
}

#[test]
fn sensitive_handoff_fields_are_rejected() {
    for key in ["goal", "done", "remaining", "check"] {
        for text in [
            r#"{"password":"synthetic_example"}"#,
            "Authorization: Bearer synthetic_example",
            "export SERVICE_API_KEY=synthetic_example",
            "şifre=synthetic_example",
        ] {
            let mut task = json!({"goal":"Test"});
            task[key] = json!(text);
            assert!(preview(&task).is_err());
        }
    }
    assert!(preview(&json!({"goal":"Parola alanına hata mesajı ekle."})).is_ok());
}
#[test]
fn quotas() {
    let mut v = json!({"kind":"code","goal":"test","codex":"low","antigravity":"available"});
    assert_eq!(preview(&v).unwrap()["agent"], "local");
    v["shareable"] = json!(true);
    assert_eq!(preview(&v).unwrap()["agent"], "antigravity");
    v["antigravity"] = json!("exhausted");
    assert_eq!(preview(&v).unwrap()["agent"], "wait");
    v["urgent"] = json!(true);
    assert_eq!(preview(&v).unwrap()["agent"], "codex");
    v["goal"] = json!("token=123456789");
    assert!(preview(&v).is_err());
}

const INVALID: &str = "Görev kaydı veya kaynak listesi geçersiz.";
fn source_name(name: &str, seen: &mut std::collections::HashSet<String>) -> Result<()> {
    if !crate::workspace::Workspace::valid_text_name(name)
        || SECRET.is_match(name)
        || !seen.insert(name.to_lowercase().replace('\\', "/"))
    {
        return Err(INVALID);
    }
    Ok(())
}
fn validate_checkpoint(value: &Value) -> Result<()> {
    if value.as_object().is_none_or(|v| v.len() != 8)
        || value["version"].as_u64() != Some(1)
        || !["goal", "kind", "done", "remaining", "check", "created"]
            .iter()
            .all(|k| value[*k].is_string())
        || value["created"]
            .as_str()
            .is_none_or(|t| t.is_empty() || t.len() > 64 || t.chars().any(char::is_control))
        || value["sources"]
            .as_object()
            .is_none_or(|sources| sources.len() > 5)
    {
        return Err(INVALID);
    }
    preview(value)?;
    Ok(())
}
pub fn save_task(
    ws: &crate::workspace::Workspace,
    v: &Value,
    target: &std::path::Path,
) -> Result<Value> {
    use std::time::{SystemTime, UNIX_EPOCH};
    let target = std::path::absolute(target).map_err(|_| INVALID)?;
    if target.extension().is_none_or(|s| s != "json")
        || target
            .parent()
            .ok_or(INVALID)?
            .canonicalize()
            .map_err(|_| INVALID)?
            .starts_with(&ws.0)
    {
        return Err("Proje dışında yeni bir JSON dosyası seç.");
    }
    let paths = v["paths"].as_array().ok_or(INVALID)?;
    if paths.len() > 5 {
        return Err(INVALID);
    }
    let mut sources = json!({});
    let mut seen = std::collections::HashSet::new();
    for path in paths {
        let name = path.as_str().ok_or(INVALID)?;
        source_name(name, &mut seen)?;
        sources[name] = json!(crate::digest(ws.read(name)?.as_bytes()));
    }
    let mut data = json!({"version":1,"created":SystemTime::now().duration_since(UNIX_EPOCH).map_err(|_|INVALID)?.as_secs().to_string(),"sources":sources});
    for k in ["goal", "kind", "done", "remaining", "check"] {
        data[k] = v.get(k).cloned().unwrap_or_else(|| json!(""));
    }
    validate_checkpoint(&data)?;
    let bytes = serde_json::to_vec_pretty(&data).map_err(|_| INVALID)?;
    if bytes.len() > 131072 {
        return Err(INVALID);
    }
    crate::checkpoint::save_new(&target, &bytes)?;
    Ok(json!({"info":format!("Görev kaydedildi. {} kaynak özeti eklendi.",paths.len())}))
}

// serde_json::Value alone silently replaces duplicate fields with the last value.
enum TaskMap {
    Record,
    Sources,
}

impl<'de> serde::de::Visitor<'de> for TaskMap {
    type Value = Value;
    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("a task or source map with distinct keys")
    }
    fn visit_map<A: serde::de::MapAccess<'de>>(
        self,
        mut map: A,
    ) -> std::result::Result<Value, A::Error> {
        use serde::de::Error;
        let mut fields = serde_json::Map::new();
        let limit = match self {
            Self::Record => 8,
            Self::Sources => 5,
        };
        while let Some(key) = map.next_key::<String>()? {
            if fields.contains_key(&key) || fields.len() >= limit {
                return Err(A::Error::custom(INVALID));
            }
            let value = if matches!(self, Self::Record) && key == "sources" {
                map.next_value_seed(Self::Sources)?
            } else {
                map.next_value::<Value>()?
            };
            fields.insert(key, value);
        }
        Ok(Value::Object(fields))
    }
}
impl<'de> serde::de::DeserializeSeed<'de> for TaskMap {
    type Value = Value;
    fn deserialize<D: serde::Deserializer<'de>>(
        self,
        d: D,
    ) -> std::result::Result<Value, D::Error> {
        d.deserialize_map(self)
    }
}

fn parse_task(bytes: &[u8]) -> Result<Value> {
    use serde::de::DeserializeSeed;
    let mut de = serde_json::Deserializer::from_slice(bytes);
    let record = TaskMap::Record.deserialize(&mut de).map_err(|_| INVALID)?;
    de.end().map_err(|_| INVALID)?;
    validate_checkpoint(&record)?;
    Ok(record)
}

pub fn review_task(ws: &crate::workspace::Workspace, path: &std::path::Path) -> Result<Value> {
    use std::io::Read;
    if !crate::workspace::safe(path) {
        return Err(INVALID);
    }
    let path = path.canonicalize().map_err(|_| INVALID)?;
    let mut bytes = vec![];
    crate::workspace::checked_file(&path, false, 131072)?
        .0
        .take(131073)
        .read_to_end(&mut bytes)
        .map_err(|_| INVALID)?;
    if bytes.len() > 131072 {
        return Err(INVALID);
    }
    let record = parse_task(&bytes)?;
    let mut seen = std::collections::HashSet::new();
    let mut rows = vec![];
    let mut changed = vec![];
    for (name, expected) in record["sources"].as_object().ok_or(INVALID)? {
        source_name(name, &mut seen)?;
        let hash = expected.as_str().ok_or(INVALID)?;
        if hash.len() != 64
            || !hash
                .bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        {
            return Err(INVALID);
        }
        let state = match ws.read_for_review(name) {
            Ok(text) if crate::digest(text.as_bytes()) == hash => "unchanged",
            Ok(_) => "changed",
            Err("missing") => "missing",
            Err(_) => "unavailable",
        };
        if state != "unchanged" {
            changed.push(name)
        }
        rows.push(json!({"path":name,"state":state}));
    }
    Ok(
        json!({"checkpoint":record,"sources":rows,"changed_sources":changed,"requires_review":!changed.is_empty()}),
    )
}

#[test]
fn task_checkpoint_detects_changes_without_exporting_source_text() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("source");
    std::fs::create_dir(&root).unwrap();
    let ws = crate::workspace::Workspace::new(&root).unwrap();
    for name in ["a.md", "b.md", "c.md"] {
        std::fs::write(root.join(name), "private source content").unwrap();
    }
    let file = d.path().join("handoff.json");
    let mut task =
        json!({"kind":"code","goal":"İş","paths":["a.md","b.md","c.md"],"shareable":true});
    save_task(&ws, &task, &file).unwrap();
    assert!(save_task(&ws, &task, &file).is_err());
    let raw = std::fs::read_to_string(&file).unwrap();
    assert!(parse_task(raw.replacen('{', r#"{"goal":"other","#, 1).as_bytes()).is_err());
    assert!(
        parse_task(
            raw.replacen(r#""a.md":"#, r#""a\u002emd":"other","a.md":"#, 1)
                .as_bytes()
        )
        .is_err()
    );
    assert!(parse_task(format!("{raw} {{}}").as_bytes()).is_err());
    assert!(!raw.contains("private source content") && !raw.contains("shareable"));
    assert_eq!(review_task(&ws, &file).unwrap()["requires_review"], false);
    std::fs::write(root.join("a.md"), "changed").unwrap();
    std::fs::rename(root.join("b.md"), root.join("moved.md")).unwrap();
    let reopened = crate::workspace::Workspace::new(&root).unwrap();
    let result = review_task(&reopened, &file).unwrap();
    assert_eq!(result["changed_sources"], json!(["a.md", "b.md"]));
    assert_eq!(result["requires_review"], true);
    assert_eq!(
        result["sources"],
        json!([
            {"path":"a.md","state":"changed"},
            {"path":"b.md","state":"missing"},
            {"path":"c.md","state":"unchanged"}
        ])
    );
    std::fs::write(root.join("b.md"), [0xff]).unwrap();
    let unreadable = review_task(&reopened, &file).unwrap();
    assert_eq!(unreadable["sources"][1]["state"], "unavailable");
    assert_eq!(unreadable["requires_review"], true);
    for invalid in [
        json!(["a.md", "A.md"]),
        json!(["../a.md"]),
        json!(["memory/private.md"]),
    ] {
        task["paths"] = invalid;
        assert!(save_task(&ws, &task, &d.path().join("invalid.json")).is_err());
    }
}
