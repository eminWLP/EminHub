use crate::Result;
use serde_json::{Value, json};
const BAD: &str = "SearxNG yanıtı alınamadı. Yerel sunucuyu ve JSON desteğini kontrol et.";
pub fn web(query: &str, port: u16) -> Result<Value> {
    if port < 1024
        || query.trim().is_empty()
        || query.chars().count() > 512
        || query.chars().any(char::is_control)
    {
        return Err("Sorgu 1–512 karakter, bağlantı noktası 1024–65535 olmalı.");
    }
    let mut response = crate::model::agent(15)
        .get(format!("http://127.0.0.1:{port}/search"))
        .query("q", query)
        .query("format", "json")
        .call()
        .map_err(|_| BAD)?;
    if !response.status().is_success() {
        return Err(BAD);
    }
    let raw = response
        .body_mut()
        .with_config()
        .limit(2097152)
        .read_to_vec()
        .map_err(|_| BAD)?;
    parse(serde_json::from_slice(&raw).map_err(|_| BAD)?)
}
fn parse(data: Value) -> Result<Value> {
    let mut rows = vec![];
    for result in data["results"].as_array().ok_or(BAD)? {
        let Some(url) = result["url"].as_str() else {
            continue;
        };
        if url.len() > 2000 || url.chars().any(|c| c.is_control() || c.is_whitespace()) {
            continue;
        }
        let Ok(uri) = url.parse::<ureq::http::Uri>() else {
            continue;
        };
        if !matches!(uri.scheme_str(), Some("http" | "https"))
            || uri.host().is_none()
            || uri.authority().is_some_and(|a| a.as_str().contains('@'))
        {
            continue;
        }
        let text = |k: &str, n| {
            result[k]
                .as_str()
                .unwrap_or_default()
                .chars()
                .take(n)
                .collect::<String>()
        };
        rows.push(
            json!({"path":url,"text":format!("{} — {}",text("title",150),text("content",340))}),
        );
        if rows.len() == 5 {
            break;
        }
    }
    Ok(json!({"rows":rows,"source":"SearxNG · Dış içerik, doğrulamadan kullanma."}))
}
#[test]
fn only_http_sources() {
    let v=parse(json!({"results":[{"url":"file:///private"},{"url":"https://user:pass@example.org"},{"url":"https://example.org","title":"Çalışma"}]})).unwrap();
    assert_eq!(v["rows"].as_array().unwrap().len(), 1);
    assert!(web("", 8080).is_err());
    assert!(web("a", 80).is_err());
}
