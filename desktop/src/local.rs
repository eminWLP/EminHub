//! Closed local adapters. No dynamic loading and no credential or network interface.
use crate::Result;
use serde_json::{Value, json};
pub fn count(version: &str, bytes: &[u8]) -> Result<Value> {
    let bad = "Geçersiz metin veya sürüm";
    if bytes.len() > 65536 {
        return Err(bad);
    }
    let v: Value = serde_json::from_slice(bytes).map_err(|_| bad)?;
    if v.as_object().is_none_or(|m| m.len() != 1) {
        return Err(bad);
    }
    let text = v["text"]
        .as_str()
        .filter(|s| !s.contains('\0'))
        .ok_or(bad)?;
    let words = match version {
        "v1" => text.split_ascii_whitespace().count(),
        "v2" => text.split_whitespace().count(),
        _ => return Err(bad),
    };
    Ok(json!({"words":words,"version":version}))
}

// Session metadata is deliberately ephemeral. Selection never authenticates.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Provider {
    Codex,
    Agy,
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct Scope<'a> {
    pub project: &'a str,
    pub provider: Provider,
    pub label: &'a str,
    pub purpose: &'a str,
}
#[derive(Default)]
pub struct Selection<'a> {
    current: Option<Scope<'a>>,
    generation: u64,
    audit: Vec<(u64, Option<Provider>)>,
}
impl<'a> Selection<'a> {
    pub fn select(&mut self, scope: Option<Scope<'a>>) -> Result<u64> {
        if scope.is_some_and(|s| {
            [s.project, s.label, s.purpose]
                .iter()
                .any(|v| v.trim().is_empty() || v.len() > 80 || v.chars().any(char::is_control))
        }) {
            return Err("Kapsam eksik");
        }
        self.generation = self.generation.checked_add(1).ok_or("Sürüm doldu")?;
        self.current = scope;
        self.audit
            .push((self.generation, scope.map(|s| s.provider)));
        Ok(self.generation)
    }
    pub fn matches(&self, scope: Scope<'_>, generation: u64) -> bool {
        self.current == Some(scope) && self.generation == generation
    }
}
// Offline publication design. Nothing here can dispatch an operation.
pub fn publication_preview(channel: &str, asset: &str, action: &str) -> Result<Value> {
    if !matches!(action, "upload" | "publish")
        || channel.is_empty()
        || channel.len() > 64
        || !channel
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-')
        || asset.len() != 64
        || !asset.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return Err("Paket kapsamı geçersiz");
    }
    let key = crate::digest(format!("v1/{channel}/{asset}/{action}").as_bytes());
    Ok(
        json!({"action":action,"channel":channel,"key":key,"state":"waiting_approval","dispatch":false,"automaticRetry":false}),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn change_revokes_old_context() {
        let a = Scope {
            project: "alpha",
            provider: Provider::Codex,
            label: "work",
            purpose: "review",
        };
        let mut s = Selection::default();
        let rev = s.select(Some(a)).unwrap();
        assert!(s.matches(a, rev));
        for other in [
            Scope { label: "home", ..a },
            Scope {
                project: "beta",
                ..a
            },
            Scope {
                provider: Provider::Agy,
                ..a
            },
            Scope {
                purpose: "publish",
                ..a
            },
        ] {
            assert!(!s.matches(other, rev))
        }
        s.select(None).unwrap();
        s.select(Some(a)).unwrap();
        assert!(!s.matches(a, rev));
        assert_eq!(s.audit.len(), 3)
    }
    #[test]
    fn independent_publication_gates() {
        let hash = crate::digest(b"clip");
        let plan = |c, a| publication_preview(c, &hash, a).unwrap();
        let v = plan("one", "upload");
        assert_ne!(v["key"], plan("one", "publish")["key"]);
        assert_ne!(v["key"], plan("two", "upload")["key"]);
        assert_eq!(v["dispatch"], false);
        assert_eq!(v["automaticRetry"], false);
        assert!(publication_preview("../two", &hash, "upload").is_err())
    }
}
