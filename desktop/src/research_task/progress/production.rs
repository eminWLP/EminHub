use super::*;

pub(super) fn advance(
    w: &mut Work,
    db: &mut Connection,
    ws: &Workspace,
    cmd: &Value,
    previous: Option<(i64, Value)>,
    cancel: &AtomicBool,
    pause: &AtomicBool,
) -> Result<()> {
    if cmd["job"] != w.id || w.id.is_empty() {
        return Err(SCOPE);
    }
    if cmd["action"] == "prepare" {
        if w.state != "completed" {
            return Err(INVALID);
        }
        let (_, snap) = previous.ok_or(INVALID)?;
        if snap["kind"].is_string() {
            return Err(INVALID);
        }
        let kind = cmd["kind"].as_str().ok_or(INVALID)?;
        if !crate::decision::production_enabled(kind) {
            return Err(SCOPE);
        }
        let indices = cmd["indices"].as_array().ok_or(SCOPE)?;
        if indices.is_empty() || indices.len() > LIMIT {
            return Err(SCOPE);
        }
        let mut rows = Vec::new();
        for i in indices {
            let index = usize::try_from(i.as_u64().ok_or(SCOPE)?).map_err(|_| SCOPE)?;
            let row = snap["rows"].get(index).ok_or(SCOPE)?;
            if rows.contains(row) {
                return Err(SCOPE);
            }
            rows.push(row.clone());
        }
        w.data = json!({"kind":kind,"parent":w.id,"files":0,"line":0,
    "snapshot":{"kind":kind,"parent":w.id,"rows":rows,"limited":snap["limited"],"scanned":snap["scanned"]}});
        w.save(db, "ready", "")?;
        w.save(db, "running", "")?;
        return w.save(db, "paused", "review");
    }
    if !matches!(w.state.as_str(), "paused" | "ready") || !w.data["kind"].is_string() {
        return Err(INVALID);
    }
    if !crate::decision::production_enabled(w.data["kind"].as_str().ok_or(SCOPE)?) {
        return Err(SCOPE);
    }
    w.save(db, "running", "")?;
    let rows = w.data["snapshot"]["rows"].as_array().ok_or(DB)?.clone();
    for (i, row) in rows.iter().enumerate() {
        if cancel.load(Ordering::Acquire) {
            return w.save(db, "cancelled", "user");
        }
        let content = ws.read(row["path"].as_str().ok_or(DB)?);
        if !content.is_ok_and(|s| {
            row["sha256"] == digest(s.as_bytes())
                && row["line"]
                    .as_u64()
                    .is_some_and(|n| n > 0 && n <= s.lines().count() as u64)
        }) {
            return w.save(db, "failed", "changed");
        }
        if i as u64 >= w.data["files"].as_u64().unwrap_or(0) {
            w.data["files"] = json!(i + 1);
            w.save(db, "running", "")?;
        }
        if pause.load(Ordering::Acquire) {
            return w.save(db, "paused", "user");
        }
    }
    w.save(db, "verifying", "")?;
    if cancel.load(Ordering::Acquire) {
        return w.save(db, "cancelled", "user");
    }
    w.save(db, "completed", "")
}
