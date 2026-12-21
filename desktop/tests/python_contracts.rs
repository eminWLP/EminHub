//! Rust counterparts of the named Python regressions. All data is synthetic.
use eminhub_desktop::{
    chat, checkpoint, handoff, mcp,
    notes::{self, Notes},
    routing, search,
    workspace::Workspace,
};
use serde_json::{Value, json};
use std::fs;
use tempfile::tempdir;

fn route(s: &str, names: &[&str]) -> eminhub_desktop::Result<Value> {
    routing::select(
        s,
        &json!({"general":"base","research":"reader","code":"coder"}),
        &names.iter().map(|s| s.to_string()).collect::<Vec<_>>(),
    )
}
#[test]
fn selects_installed_specialist() {
    assert_eq!(
        route("Python kod yaz", &["base", "coder"]).unwrap()["model"],
        "coder"
    );
    assert_eq!(
        route("Kaynak araştır", &["base", "reader"]).unwrap()["model"],
        "reader"
    )
}
#[test]
fn falls_back_or_reports_missing_model() {
    assert_eq!(route("debug", &["base"]).unwrap()["model"], "base");
    assert!(route("debug", &[]).is_err())
}
#[test]
fn resolves_implicit_latest_tag() {
    assert_eq!(
        route("debug", &["base:latest", "coder:latest"]).unwrap()["model"],
        "coder:latest"
    )
}
#[test]
fn configuration_validation() {
    for cfg in [
        json!({}),
        json!({"general":""}),
        json!({"general":"base","unknown":"x"}),
        json!([]),
    ] {
        assert!(routing::select("hello", &cfg, &["base".into()]).is_err())
    }
    let d = tempdir().unwrap();
    let p = d.path().join("routes.json");
    fs::write(&p, r#"{"general":"base"}"#).unwrap();
    assert_eq!(
        routing::select("hello", &routing::load(&p).unwrap(), &["base".into()]).unwrap()["category"],
        "general"
    )
}
#[test]
fn embedded_substrings_do_not_trigger_specialists() {
    for s in [
        "Barkod nasıl okunur?",
        "Unicode nedir?",
        "Kaynakçı maaşı",
        "resources",
    ] {
        assert_eq!(
            route(s, &["base", "coder", "reader"]).unwrap()["model"],
            "base"
        )
    }
}
#[test]
fn inflections_and_punctuation() {
    for s in ["KODUMU düzelt", "hata: ayıkla", "debugging", "python3"] {
        assert_eq!(routing::classify(s), "code")
    }
    for s in ["Kaynakları bul", "ARAŞTIRMA yap", "karşılaştırabilir misin"] {
        assert_eq!(routing::classify(s), "research")
    }
}
#[test]
fn turkish_case_variants() {
    let d = tempdir().unwrap();
    let root = d.path();
    fs::write(root.join("guide.txt"), "İSTANBUL araştırma").unwrap();
    let ws = Workspace::new(root).unwrap();
    assert_eq!(
        ws.search("istanbul", 20, false).unwrap()[0]["path"],
        "guide.txt"
    );
    assert_eq!(
        ws.search("ARAŞTIRMA", 20, true).unwrap()[0]["path"],
        "guide.txt"
    );
    let db = Notes::open(&root.join("n.db")).unwrap();
    db.add("İSTANBUL").unwrap();
    assert_eq!(db.find("istanbul", false).unwrap().len(), 1);
    assert_eq!(routing::classify("ARAŞTIRMA"), "research")
}
#[test]
fn late_match_is_visible_in_long_unicode_lines() {
    let d = tempdir().unwrap();
    fs::write(
        d.path().join("long.md"),
        format!(
            "heading\n{}İSTANBUL{}",
            "ü ".repeat(2500),
            " açık".repeat(300)
        ),
    )
    .unwrap();
    for ranked in [false, true] {
        let r = Workspace::new(d.path())
            .unwrap()
            .search("istanbul", 20, ranked)
            .unwrap();
        assert_eq!(r.len(), 1);
        assert_eq!(r[0]["line"], 2);
        let t = r[0]["text"].as_str().unwrap();
        assert!(t.contains("İSTANBUL"));
        assert!(t.chars().count() <= 500)
    }
}
#[test]
fn empty_normalized_queries_do_not_match_every_file() {
    let d = tempdir().unwrap();
    fs::write(d.path().join("a.txt"), "hello").unwrap();
    for ranked in [true, false] {
        assert!(
            Workspace::new(d.path())
                .unwrap()
                .search("\u{307}", 20, ranked)
                .unwrap()
                .is_empty()
        )
    }
}
#[test]
fn ranks_multiple_terms_and_ignores_unrelated_notes() {
    let d = tempdir().unwrap();
    let db = Notes::open(&d.path().join("n.db")).unwrap();
    db.add("Python installation").unwrap();
    let id = db.add("Python SQLite migration").unwrap();
    db.add("Garden watering").unwrap();
    let rows = db.find("python sqlite", true).unwrap();
    assert_eq!(rows.len(), 2);
    assert_eq!(rows[0]["id"], id);
    let mut items = rows;
    search::rank("", &mut items, "content", 10);
    assert!(items.is_empty())
}
#[test]
fn query_validation_and_ties() {
    let d = tempdir().unwrap();
    let db = Notes::open(&d.path().join("n.db")).unwrap();
    db.add("hello").unwrap();
    db.add("hello").unwrap();
    assert!(db.find(&"x".repeat(4097), true).is_err());
    assert_eq!(db.find("HELLO", true).unwrap()[0]["id"], 2)
}
#[test]
fn private_and_mechanical() {
    for (kind, share, expected) in [("code", false, "local"), ("mechanical", true, "tools")] {
        assert_eq!(
            handoff::preview(
                &json!({"goal":"demo","kind":kind,"shareable":share,"codex":"available"})
            )
            .unwrap()["agent"],
            expected
        )
    }
}
#[test]
fn limits_and_priority() {
    for (a, b, urgent, pref, expected) in [
        ("unknown", "exhausted", false, "auto", "wait"),
        ("low", "exhausted", false, "auto", "wait"),
        ("low", "exhausted", true, "auto", "codex"),
        ("exhausted", "available", false, "auto", "antigravity"),
        (
            "available",
            "available",
            false,
            "antigravity",
            "antigravity",
        ),
    ] {
        let cmd = json!({"goal":"demo","kind":"code","shareable":true,"codex":a,"antigravity":b,"preferred":pref,"urgent":urgent});
        assert_eq!(handoff::preview(&cmd).unwrap()["agent"], expected)
    }
}
#[test]
fn rejects_sensitive_input() {
    for key in ["goal", "remaining", "check", "done"] {
        let mut cmd = json!({"goal":"demo"});
        cmd[key] = json!("password=synthetic12345");
        assert!(handoff::preview(&cmd).is_err())
    }
}
#[test]
fn cli_offline() {
    use std::{
        io::Write,
        process::{Command, Stdio},
    };
    let mut child = Command::new(env!("CARGO_BIN_EXE_eminhub-cli"))
        .arg("handoff")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let request = json!({"kind":"research","goal":"demo","shareable":true,"antigravity":"available","remaining":"TODO"});
    child
        .stdin
        .take()
        .unwrap()
        .write_all(request.to_string().as_bytes())
        .unwrap();
    let result = child.wait_with_output().unwrap();
    assert!(result.status.success());
    let data: Value = serde_json::from_slice(&result.stdout).unwrap();
    assert_eq!(data["agent"], "antigravity");
    assert!(data["preview"].as_str().unwrap().contains("TODO"))
}
#[test]
fn protocol_and_tool_errors() {
    let d = tempdir().unwrap();
    fs::write(d.path().join("a.txt"), "hello").unwrap();
    let ws = Workspace::new(d.path()).unwrap();
    let call = |method: &str, params: Value| {
        mcp::handle(
            &ws,
            json!({"jsonrpc":"2.0","id":1,"method":method,"params":params})
                .to_string()
                .as_bytes(),
        )
        .unwrap()
    };
    assert_eq!(
        call("tools/list", json!({}))["result"]["tools"]
            .as_array()
            .unwrap()
            .len(),
        4
    );
    assert_eq!(
        call(
            "tools/call",
            json!({"name":"read_file","arguments":{"path":"a.txt"}})
        )["result"]["content"][0]["text"],
        "hello"
    );
    for args in [
        json!({"name":"read_file","arguments":{"path":"../a.txt"}}),
        json!({"name":"read_file","arguments":[]}),
        json!({"name":"search_files","arguments":{"query":"hello","limit":true}}),
    ] {
        assert_eq!(call("tools/call", args)["result"]["isError"], true)
    }
    assert_eq!(call("unknown", json!({}))["error"]["code"], -32601);
    for params in [json!([1]), json!([])] {
        assert_eq!(call("ping", params)["error"]["code"], -32602)
    }
    assert_eq!(mcp::handle(&ws, b"{").unwrap()["error"]["code"], -32700);
    assert!(
        mcp::handle(
            &ws,
            br#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#
        )
        .is_none()
    )
}
#[test]
fn unrelated_database_is_unchanged() {
    let d = tempdir().unwrap();
    let p = d.path().join("a.db");
    rusqlite::Connection::open(&p)
        .unwrap()
        .execute_batch("CREATE TABLE other(x)")
        .unwrap();
    let before = fs::read(&p).unwrap();
    assert!(Notes::open(&p).is_err());
    assert_eq!(fs::read(&p).unwrap(), before)
}
#[test]
fn incompatible_notes_and_triggers_are_rejected() {
    for sql in [
        "CREATE TABLE notes(id INTEGER PRIMARY KEY,content TEXT)",
        "CREATE TABLE notes(id INTEGER PRIMARY KEY,content TEXT NOT NULL,created_at TEXT NOT NULL);CREATE TRIGGER t AFTER INSERT ON notes BEGIN SELECT 1;END;",
    ] {
        let d = tempdir().unwrap();
        let p = d.path().join("n.db");
        rusqlite::Connection::open(&p)
            .unwrap()
            .execute_batch(sql)
            .unwrap();
        assert!(Notes::open(&p).is_err());
        assert!(Notes::read_only(&p).is_err())
    }
}
#[test]
fn non_sqlite_file_is_preserved() {
    let d = tempdir().unwrap();
    let p = d.path().join("bad");
    fs::write(&p, "keep this").unwrap();
    assert!(Notes::open(&p).is_err());
    assert_eq!(fs::read_to_string(p).unwrap(), "keep this")
}
#[test]
fn streaming_limit_preserves_previous_backup() {
    let d = tempdir().unwrap();
    let db = Notes::open(&d.path().join("notes.db")).unwrap();
    let target = d.path().join("backup.json");
    fs::write(&target, "keep").unwrap();
    for _ in 0..16 {
        db.add(&"漢".repeat(100000)).unwrap();
    }
    assert!(
        db.backup()
            .and_then(|v| checkpoint::save_new(&target, v.to_string().as_bytes()))
            .is_err()
    );
    assert_eq!(fs::read_to_string(target).unwrap(), "keep")
}
#[test]
fn keeps_complete_recent_turns() {
    let history = json!([{"role":"user","content":"a".repeat(31990)},{"role":"assistant","content":"answer"},{"role":"user","content":"new"},{"role":"assistant","content":"reply"}]);
    let result = chat::prompt(&json!({"draft":"now","history":history})).unwrap();
    assert_eq!(
        result["messages"],
        json!([history[2],history[3],{"role":"user","content":"now"}])
    );
    assert_eq!(history.as_array().unwrap().len(), 4)
}
#[test]
fn never_sends_orphan_assistant_or_incomplete_turn() {
    let history =
        json!([{"role":"assistant","content":"orphan"},{"role":"user","content":"unfinished"}]);
    assert_eq!(
        chat::prompt(&json!({"draft":"now","history":history})).unwrap()["messages"],
        json!([{"role":"user","content":"now"}])
    );
    assert!(chat::prompt(&json!({"draft":"a".repeat(32001),"history":history})).is_err())
}
#[test]
fn duplicated_note_ids_abort_restore() {
    let d = tempdir().unwrap();
    let p = d.path().join("data.json");
    let out = d.path().join("notes.db");
    let n = json!({"id":3,"content":"hello","created_at":"time"});
    fs::write(&p, json!({"version":1,"notes":[n,n]}).to_string()).unwrap();
    assert!(notes::restore(&p, &out).is_err());
    assert!(!out.exists())
}
