#![cfg(test)]
use super::*;
use serde_json::json;

#[test]
fn template_inserts_assets_without_reinterpreting_them() {
    assert_eq!(
        fill_template(
            "A/*one*/B/*two*/",
            &[("/*one*/", "/*two*/"), ("/*two*/", "C")]
        ),
        Ok("A/*two*/BC".to_owned())
    );
    assert!(fill_template("xx", &[("missing", "")]).is_err());
    assert!(fill_template("xx", &[("x", "")]).is_err());
}

#[test]
fn production_html_excludes_test_assets() {
    let mut config = AppConfig::from_args();
    config.test = false;
    let production = build_html(config).unwrap();
    assert!(!production.contains("function studioClip("));
    assert!(!production.contains("const timings={}"));
    assert!(!production.contains("'unsafe-inline'"));
    assert!(production.contains("script-src 'sha256-"));
    assert!(production.contains("style-src-attr 'none'"));
    config.test = true;
    config.board_test = false;
    let test = build_html(config).unwrap();
    assert!(test.contains("function studioClip("));
    assert!(test.contains("const timings={}"));
}

#[test]
fn csp_hash_matches_sha256_base64() {
    assert_eq!(
        csp_hash("abc"),
        "'sha256-ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0='"
    );
    assert_eq!(normalized_hash("a\r\nb"), normalized_hash("a\nb"));
}

#[test]
fn reply_is_a_json_string_literal_and_round_trips() {
    let value = json!({"__proto__": "</script><script>alert('x')</script>\u{2028}&"});
    let script = receive_script(&value).unwrap();
    assert!(!script.contains('<'));
    assert!(!script.contains('\u{2028}'));
    let literal = script
        .strip_prefix("window.receive(JSON.parse(")
        .unwrap()
        .strip_suffix("))")
        .unwrap();
    let json: String = serde_json::from_str(literal).unwrap();
    assert_eq!(serde_json::from_str::<Value>(&json).unwrap(), value);
}
