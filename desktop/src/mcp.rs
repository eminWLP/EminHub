use crate::{Result, workspace::Workspace};
use serde_json::{Value, json};
use std::io::{BufRead, Read, Write};
fn tools() -> Value {
    let mut list = vec![];
    for name in crate::decision::MCP_TOOLS {
        let mut p = json!({});
        let mut required = vec![];
        if name == "read_file" {
            p["path"] = json!({"type":"string"});
            required.push("path")
        } else {
            p["limit"] = json!({"type":"integer","minimum":1,"maximum":maximum(name)});
            if name != "list_files" {
                p["query"] = json!({"type":"string"});
                required.push("query")
            }
        }
        list.push(json!({"name":name,"description":"Read-only local text workspace","inputSchema":{"type":"object","properties":p,"required":required,"additionalProperties":false}}));
    }
    json!({"tools":list})
}
fn maximum(name: &str) -> usize {
    match name {
        "list_files" => 1000,
        "ranked_search" => 20,
        _ => 100,
    }
}
pub fn call(ws: &Workspace, name: &str, args: &Value) -> Result<String> {
    let err = "Invalid arguments";
    if !crate::decision::MCP_TOOLS.contains(&name) {
        return Err(err);
    }
    let map = args.as_object().ok_or(err)?;
    if name == "read_file" && map.len() == 1 {
        return ws.read(args["path"].as_str().ok_or(err)?);
    }
    let limit = match map.get("limit") {
        None => {
            if name == "list_files" {
                100
            } else {
                20
            }
        }
        Some(n) => n.as_u64().ok_or(err)? as usize,
    };
    if !(1..=maximum(name)).contains(&limit) {
        return Err(err);
    }
    let rows = match name {
        "list_files" if map.keys().all(|k| k == "limit") => ws.list(limit),
        "search_files" | "ranked_search" if map.keys().all(|k| k == "limit" || k == "query") => ws
            .search(
                args["query"].as_str().ok_or(err)?,
                limit,
                name == "ranked_search",
            )?,
        _ => return Err(err),
    };
    Ok(Value::Array(rows).to_string())
}
fn error(id: Value, code: i32, message: &str) -> Value {
    json!({"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message}})
}
pub fn handle(ws: &Workspace, raw: &[u8]) -> Option<Value> {
    let Ok(req) = serde_json::from_slice::<Value>(raw) else {
        return Some(error(Value::Null, -32700, "Parse error"));
    };
    if req["jsonrpc"] != "2.0" || !req["method"].is_string() {
        return Some(error(Value::Null, -32600, "Invalid request"));
    }
    let id = req.get("id")?.clone();
    if !(id.is_null() || id.is_number() || id.is_string()) {
        return Some(error(Value::Null, -32600, "Invalid id"));
    }
    let empty = json!({});
    let params = req.get("params").unwrap_or(&empty);
    if !params.is_object() {
        return Some(error(id, -32602, "Invalid params"));
    }
    let result = match req["method"].as_str()? {
        "initialize" => {
            let protocol = params["protocolVersion"].as_str().unwrap_or("2024-11-05");
            json!({"protocolVersion":protocol,"capabilities":{"tools":{}},"serverInfo":{"name":"EminHub","version":env!("CARGO_PKG_VERSION")}})
        }
        "ping" => json!({}),
        "tools/list" => tools(),
        "tools/call" => match call(
            ws,
            params["name"].as_str().unwrap_or(""),
            params.get("arguments").unwrap_or(&empty),
        ) {
            Ok(s) => json!({"content":[{"type":"text","text":s}]}),
            Err(e) => json!({"isError":true,"content":[{"type":"text","text":e}]}),
        },
        _ => return Some(error(id, -32601, "Method not found")),
    };
    Some(json!({"jsonrpc":"2.0","id":id,"result":result}))
}
pub fn serve(ws: &Workspace) -> std::io::Result<()> {
    let mut input = std::io::stdin().lock();
    let mut out = std::io::stdout().lock();
    let mut line = Vec::new();
    loop {
        line.clear();
        let n = (&mut input).take(1048577).read_until(b'\n', &mut line)?;
        if n == 0 {
            break;
        }
        let response = if n > 1048576 {
            if !line.ends_with(b"\n") {
                input.skip_until(b'\n')?;
            }
            Some(error(Value::Null, -32600, "Request too large"))
        } else {
            handle(ws, &line)
        };
        if let Some(r) = response {
            writeln!(out, "{r}")?;
            out.flush()?
        }
    }
    Ok(())
}
#[test]
fn rpc() {
    let d = tempfile::tempdir().unwrap();
    let w = Workspace::new(d.path()).unwrap();
    assert!(
        handle(
            &w,
            br#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#
        )
        .is_none()
    );
    assert_eq!(handle(&w, b"oops").unwrap()["error"]["code"], -32700);
    assert!(call(&w, "list_files", &json!({"limit":false})).is_err());
    assert_eq!(tools()["tools"].as_array().unwrap().len(), 4);
}
