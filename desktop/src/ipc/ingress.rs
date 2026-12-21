use super::{RateLimiter, busy_reply, rate_limited_reply, route};
use serde_json::{Value, json};
use std::{
    sync::mpsc::{SyncSender, TrySendError},
    time::Instant,
};

pub(crate) const NORMAL_IPC_LIMIT: usize = 1024 * 1024;
pub(crate) const CHAT_IPC_LIMIT: usize = 4 * 1024 * 1024 + 65536;
pub(crate) const ARCHIVE_IPC_LIMIT: usize = 20 * 1024 * 1024;
pub(crate) const VIDEO_IPC_LIMIT: usize = 9 * 1024 * 1024;

pub(crate) fn trusted_ipc_source(uri: &str, bytes: usize) -> bool {
    uri == "about:blank" && bytes <= ARCHIVE_IPC_LIMIT
}

// The optional ASCII header only correlates rejections and transport credits.
// Commands are always read from the parsed JSON payload.
pub(crate) fn split_envelope(raw: &str) -> (&str, Option<&str>) {
    if raw.starts_with("EH1|")
        && let Some(end) = raw.as_bytes()[..raw.len().min(128)]
            .iter()
            .position(|b| *b == b'\n')
    {
        return (&raw[end + 1..], Some(&raw[..end]));
    }
    (raw, None)
}

fn header_field(header: Option<&str>, index: usize) -> &str {
    header
        .and_then(|h| h.split('|').nth(index))
        .unwrap_or_default()
}

pub(crate) fn transport_ticket(raw: &str) -> Option<u64> {
    let (_, header) = split_envelope(raw);
    header_field(header, 6)
        .parse::<u64>()
        .ok()
        .filter(|n| *n <= 9_007_199_254_740_991)
}

fn reject(cmd: &Value, code: &str, message: &str) -> Value {
    let mut reply = busy_reply(cmd);
    reply["code"] = json!(code);
    reply["error"] = json!(message);
    reply["message"] = json!(message);
    reply
}

pub(crate) fn reject_raw(raw: &str, code: &str, message: &str) -> Value {
    let (_, header) = split_envelope(raw);
    let number = |i| header_field(header, i).parse::<u64>().ok();
    let job_field = header_field(header, 5);
    let job = if job_field.len() == 32 {
        Value::from(job_field)
    } else {
        number(5)
            .map(Value::from)
            .unwrap_or_else(|| Value::from(job_field))
    };
    let cmd = json!({"cmd":header_field(header, 1),"id":number(2),"ticket":number(3),
        "action":header_field(header, 4),"job":job});
    reject(&cmd, code, message)
}

pub(crate) fn queue_raw(
    sender: &SyncSender<String>,
    raw: String,
    reject_reply: impl FnOnce(Value, Option<u64>),
) {
    if let Err(error) = sender.try_send(raw) {
        let raw = match error {
            TrySendError::Full(raw) | TrySendError::Disconnected(raw) => raw,
        };
        reject_reply(
            reject_raw(&raw, "busy", "IPC kuyruğu dolu. Yeniden dene."),
            transport_ticket(&raw),
        );
    }
}

fn allowed_request(cmd: &Value, bytes: usize) -> bool {
    let limit = match cmd["cmd"].as_str() {
        Some("saveChats") => ARCHIVE_IPC_LIMIT,
        Some("deliver") => VIDEO_IPC_LIMIT,
        Some("send" | "save" | "export") => CHAT_IPC_LIMIT,
        _ => NORMAL_IPC_LIMIT,
    };
    bytes <= limit
}

pub(crate) fn parse_request(
    raw: &str,
    limiter: &mut RateLimiter,
) -> Result<(Value, &'static str), Value> {
    parse_request_at(raw, limiter, Instant::now())
}

fn parse_request_at(
    raw: &str,
    limiter: &mut RateLimiter,
    now: Instant,
) -> Result<(Value, &'static str), Value> {
    let (payload, _) = split_envelope(raw);
    let Ok(cmd) = serde_json::from_str::<Value>(payload) else {
        return Err(reject_raw(raw, "invalid_request", "IPC mesajı geçersiz."));
    };
    let Some(route) = route(&cmd) else {
        return Err(reject(&cmd, "invalid_request", "Bilinmeyen IPC komutu."));
    };
    if !allowed_request(&cmd, payload.len()) {
        return Err(reject(&cmd, "too_large", "IPC mesajı çok büyük."));
    }
    if !limiter.allow_at(route, now) {
        return Err(rate_limited_reply(&cmd));
    }
    Ok((cmd, route))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn burst_through_real_parser_returns_every_rejected_id() {
        let mut limiter = RateLimiter::default();
        let now = Instant::now();
        let mut accepted = 0;
        for id in 1..=1000 {
            let raw = format!("EH1|send|{id}||||{id}\n{{\"cmd\":\"send\",\"id\":{id}}}");
            match parse_request_at(&raw, &mut limiter, now) {
                Ok((cmd, route)) => {
                    accepted += 1;
                    assert_eq!(route, "send");
                    assert_eq!(cmd["id"], id);
                }
                Err(reply) => {
                    assert_eq!(reply["id"], id);
                    assert_eq!(reply["code"], "rate_limited");
                    assert_eq!(reply["type"], "done");
                }
            }
        }
        assert_eq!(accepted, 6);
        assert!(parse_request_at(r#"{"cmd":"theme","dark":true}"#, &mut limiter, now).is_ok());
    }

    #[test]
    fn invalid_and_oversized_requests_keep_their_ids() {
        let mut limiter = RateLimiter::default();
        let bad = parse_request("EH1|send|42||||9\n{", &mut limiter).unwrap_err();
        assert_eq!(bad["id"], 42);
        assert_eq!(bad["code"], "invalid_request");
        assert_eq!(transport_ticket("EH1|send|42||||9\n{"), Some(9));
        let raw = format!(
            "EH1|tool|43||||10\n{{\"cmd\":\"tool\",\"id\":43,\"padding\":\"{}\"}}",
            "x".repeat(NORMAL_IPC_LIMIT)
        );
        let large = parse_request(&raw, &mut limiter).unwrap_err();
        assert_eq!(large["id"], 43);
        assert_eq!(large["code"], "too_large");
        let rejected = reject_raw("EH1|send|44||||11\n", "too_large", "Çok büyük.");
        assert_eq!(rejected["id"], 44);
        assert_eq!(rejected["code"], "too_large");
    }

    #[test]
    fn full_raw_queue_returns_id_and_credit_for_each_rejection() {
        let (tx, _rx) = std::sync::mpsc::sync_channel(1);
        let (reply_tx, reply_rx) = std::sync::mpsc::channel();
        for id in 1..=100 {
            let reply_tx = reply_tx.clone();
            queue_raw(
                &tx,
                format!("EH1|send|{id}||||{id}\n{{}}"),
                move |reply, ticket| {
                    let _ = reply_tx.send((reply, ticket));
                },
            );
        }
        for id in 2..=100 {
            let (reply, ticket) = reply_rx.recv().expect("missing rejection");
            assert_eq!(reply["id"], id);
            assert_eq!(reply["code"], "busy");
            assert_eq!(ticket, Some(id));
        }
    }

    #[test]
    fn limits_depend_on_command_and_source() {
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
}
