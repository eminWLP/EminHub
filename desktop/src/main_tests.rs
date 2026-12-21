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

#[test]
fn ipc_limits_depend_on_command_and_source() {
    assert!(trusted_ipc_source("about:blank", ARCHIVE_IPC_LIMIT));
    assert!(!trusted_ipc_source("https://example.com", 1));
    assert!(!trusted_ipc_source("about:blank", ARCHIVE_IPC_LIMIT + 1));
    assert!(!allowed_request(
        &json!({"cmd":"tool"}),
        NORMAL_IPC_LIMIT + 1
    ));
    assert!(allowed_request(
        &json!({"cmd":"saveChats"}),
        ARCHIVE_IPC_LIMIT
    ));
    assert!(allowed_request(&json!({"cmd":"deliver"}), VIDEO_IPC_LIMIT));
    assert!(!allowed_request(
        &json!({"cmd":"deliver"}),
        VIDEO_IPC_LIMIT + 1
    ));
}

#[test]
fn full_raw_queue_rejects_each_request_with_its_id() {
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    let (replies, received) = std::sync::mpsc::channel();
    for id in 1..=3 {
        let replies = replies.clone();
        queue_raw(
            &tx,
            format!("EH1|send|{id}|||\n{{\"cmd\":\"send\",\"id\":{id}}}"),
            move |v| {
                let _ = replies.send(v);
            },
        );
    }
    let raw = rx.recv().unwrap();
    let (payload, _) = split_envelope(&raw);
    let accepted: Value = serde_json::from_str(payload).unwrap();
    assert_eq!(accepted["id"], 1);
    for id in 2..=3 {
        let reply = received.recv().unwrap();
        assert_eq!(reply["type"], "done");
        assert_eq!(reply["id"], id);
        assert!(reply["error"].is_string());
    }
}
