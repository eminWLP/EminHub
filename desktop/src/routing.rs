use crate::{
    Result,
    search::{fold, words},
};
use regex::Regex;
use serde_json::{Value, json};
use std::{io::Read, path::Path, sync::LazyLock};
static CODE: LazyLock<std::result::Result<Regex, regex::Error>> = LazyLock::new(|| {
    Regex::new(
        r"^(?:code(?:s|r|base|bases)?|coding|debug(?:ger|ging|ged)?|python[23]?|javascript|rust|kod(?:u|um|umu|umda|umun|un|unu|una|unda|da|dan|la\w*|u?muz\w*)?)$",
    )
});
static RESEARCH: LazyLock<std::result::Result<Regex, regex::Error>> = LazyLock::new(|| {
    Regex::new(
        r"^(?:research(?:ing)?|compare[ds]?|comparison|sources|araştir\w*|karşilaştir\w*|kaynak(?:lar\w*|tan|ta|li)?|kaynağ(?:i|in|ini|inda|im|imiz))$",
    )
});
pub fn classify(text: &str) -> &'static str {
    let (Ok(code), Ok(research_pattern)) = (CODE.as_ref(), RESEARCH.as_ref()) else {
        return "general";
    };
    let normalized = fold(text);
    let mut research = false;
    let mut prev = "";
    for word in words(&normalized) {
        if code.is_match(word) || (prev == "hata" && word.starts_with("ayikla")) {
            return "code";
        }
        research |= research_pattern.is_match(word);
        prev = word;
    }
    if research { "research" } else { "general" }
}
pub fn load(path: &Path) -> Result<Value> {
    let mut buf = Vec::new();
    std::fs::File::open(path)
        .and_then(|f| f.take(65537).read_to_end(&mut buf))
        .map_err(|_| "Model ayarı okunamadı.")?;
    if buf.len() > 65536 {
        return Err("Model ayarı çok büyük.");
    }
    serde_json::from_slice(&buf).map_err(|_| "Geçersiz JSON.")
}
pub fn select(text: &str, config: &Value, models: &[String]) -> Result<Value> {
    if !config["general"].is_string()
        || config.as_object().is_none_or(|m| {
            m.iter().any(|(k, v)| {
                !matches!(k.as_str(), "general" | "research" | "code")
                    || v.as_str().is_none_or(|s| s.trim().is_empty())
            })
        })
    {
        return Err("Geçersiz yönlendirme ayarı.");
    }
    if CODE.is_err() || RESEARCH.is_err() {
        return Err("Yönlendirme desenleri derlenemedi.");
    }
    let cat = classify(text);
    for key in [cat, "general"] {
        if let Some(name) = config[key].as_str() {
            let alias = format!("{name}:latest");
            let found = models.iter().find(|m| m.as_str() == name).or_else(|| {
                models
                    .iter()
                    .find(|m| !name.rsplit('/').next().unwrap_or("").contains(':') && **m == alias)
            });
            if let Some(model) = found {
                return Ok(json!({"model":model,"category":cat,"fallback":key!=cat}));
            }
        }
    }
    Err("Yapılandırılan modeller kurulu değil.")
}
#[test]
fn classify_categories() {
    for s in ["KODUMU düzelt", "Rust araştır", "hata: ayıkla", "python3"] {
        assert_eq!(classify(s), "code")
    }
    for s in ["Kaynakları bul", "ARAŞTIRMA yap", "karşılaştırabilir misin"] {
        assert_eq!(classify(s), "research")
    }
    assert_eq!(classify("barkod okuyucu"), "general");
    let cfg = json!({"general":"base","code":"coder"});
    assert_eq!(
        select("kod", &cfg, &["base:latest".into()]).unwrap()["fallback"],
        true
    );
    assert!(select("kod", &cfg, &[]).is_err());
}
