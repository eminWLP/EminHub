use super::*;

fn validate_command(cmd: &Value) -> Result<&str> {
    if cmd.as_object().is_none_or(|o| {
        o.keys().any(|k| {
            !matches!(
                k.as_str(),
                "cmd"
                    | "id"
                    | "action"
                    | "projectKey"
                    | "version"
                    | "revision"
                    | "query"
                    | "job"
                    | "before"
                    | "filter"
                    | "kind"
                    | "indices"
            )
        })
    }) {
        return Err(SCOPE);
    }
    cmd["action"].as_str().ok_or(SCOPE)
}

fn prepare_scan(w: &mut Work, db: &mut Connection, action: &str, cmd: &Value) -> Result<String> {
    if action == "resume" && w.data["kind"].is_string() {
        return Err(INVALID);
    }
    let needle = fold(cmd["query"].as_str().ok_or(SCOPE)?.trim());
    if needle.is_empty() || needle.len() > 1024 {
        return Err(AGAIN);
    }
    let fingerprint = digest(format!("local.text.v1/{}/{needle}", w.key).as_bytes());
    match action {
        "scan" => {
            if matches!(w.state.as_str(), "ready" | "paused") {
                w.state = "none".to_owned();
            }
            w.data = json!({"fingerprint":fingerprint,"files":0,"line":0,"prefix":"","snapshot":{"rows":[],"scanned":0,"limited":false}});
            w.save(db, "ready", "")?;
        }
        "resume" if w.state == "paused" || w.state == "ready" => {
            if w.data["fingerprint"] != fingerprint {
                return Err(AGAIN);
            }
            w.data["resumed"] = json!(w.data["files"].as_u64().unwrap_or(0));
        }
        _ => return Err(INVALID),
    }
    w.save(db, "running", "")?;
    Ok(needle)
}

fn finalize_scan(
    w: &mut Work,
    db: &mut Connection,
    ws: &Workspace,
    key: &str,
    result: Result<()>,
    cancel: &AtomicBool,
    pause: &AtomicBool,
) -> Result<()> {
    match result {
        Err(OLD) => return Err(OLD),
        Err(STOP) => w.save(db, "cancelled", "user")?,
        Err(e) => w.save(db, "failed", if e == CHANGED { "changed" } else { "read" })?,
        Ok(())
            if pause.load(Ordering::Acquire)
                && w.data["snapshot"]["rows"].as_array().ok_or(DB)?.len() < LIMIT =>
        {
            w.save(db, "paused", "user")?
        }
        Ok(()) => {
            w.save(db, "verifying", "")?;
            let valid = w.data["snapshot"]["rows"]
                .as_array()
                .ok_or(DB)?
                .iter()
                .all(|r| {
                    ws.read(r["path"].as_str().unwrap_or(""))
                        .is_ok_and(|s| r["sha256"] == digest(s.as_bytes()))
                });
            if cancel.load(Ordering::Acquire) {
                w.save(db, "cancelled", "user")?
            } else if !valid || ws.project_key().as_deref() != Ok(key) {
                w.save(db, "failed", "changed")?
            } else {
                w.save(db, "completed", "")?;
            }
        }
    }
    Ok(())
}

pub(in crate::research_task) fn execute(
    db: &mut Connection,
    ws: &Workspace,
    key: &str,
    cmd: &Value,
    cancel: &AtomicBool,
    pause: &AtomicBool,
    notify: &dyn Fn(Value),
) -> Result<(i64, Value, Value)> {
    let action = validate_command(cmd)?;
    let page = jobs::Page::parse(cmd)?;
    let _guard = match lock(db, key) {
        Ok(g) => Some(g),
        Err(OLD) if action == "load" => None,
        Err(e) => return Err(e),
    };
    let tx = db.transaction().map_err(|_| DB)?;
    let (version, snap) = latest(&tx, key)?;
    let mut w = Work::read(&tx, key, version)?;
    w.notify = Some(notify);
    tx.commit().map_err(|_| DB)?;
    if _guard.is_some() && matches!(w.state.as_str(), "running" | "verifying") {
        w.save(db, "paused", "interrupted")?;
    }
    let selected = cmd["job"].as_str().filter(|id| !id.is_empty());
    let previous = if let Some(id) = selected {
        jobs::select(db, &mut w, id)?
    } else {
        None
    };
    if action == "load" {
        let mut response = jobs::response(db, &w, version, snap, action, page)?;
        if let Some((v, s)) = previous {
            response.1 = s;
            response.2["resultVersion"] = json!(v);
        } else if selected.is_some() {
            response.1 = json!({"rows":[],"limited":false,"scanned":0});
            response.2["resultVersion"] = json!(0);
        }
        return Ok(response);
    }
    if cmd["version"].as_i64() != Some(version) || cmd["revision"].as_i64() != Some(w.rev) {
        return Err(OLD);
    }
    if action == "cancel" {
        w.save(db, "cancelled", "user")?;
        return jobs::response(db, &w, version, snap, action, page);
    }
    if action == "prepare" || action == "finish" {
        production::advance(&mut w, db, ws, cmd, previous, cancel, pause)?;
        let (v, mut snapshot) = latest(db, key)?;
        if w.state != "completed" {
            snapshot = json!({"rows":[],"limited":false,"scanned":0})
        }
        return jobs::response(db, &w, v, snapshot, action, page);
    }
    let needle = prepare_scan(&mut w, db, action, cmd)?;
    let result = scan(&mut w, db, ws, &needle, cancel, pause);
    finalize_scan(&mut w, db, ws, key, result, cancel, pause)?;
    let (version, snap) = latest(db, key)?;
    jobs::response(db, &w, version, snap, action, page)
}

fn read_source(
    file: File,
    len: u64,
    path: &str,
    prefix: &str,
) -> Result<(Vec<u8>, String, String)> {
    let mut bytes = Vec::new();
    file.take(MAX + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| CHANGED)?;
    if bytes.len() as u64 != len {
        return Err(CHANGED);
    }
    let sha = digest(&bytes);
    let next = digest(format!("{prefix}/{}:{sha}", digest(path.as_bytes())).as_bytes());
    Ok((bytes, sha, next))
}

// Persist the digest of the ordered file prefix, never source text. On resume
// validate bytes again, skip matching completed files and already searched lines.
pub(super) fn scan(
    w: &mut Work,
    db: &mut Connection,
    ws: &Workspace,
    needle: &str,
    cancel: &AtomicBool,
    pause: &AtomicBool,
) -> Result<()> {
    let skip = w.data["files"].as_u64().ok_or(DB)?;
    let line = w.data["line"].as_u64().ok_or(DB)?;
    let mut prefix = String::new();
    let mut files = 0u64;
    let mut budget = 64 * MAX;
    let mut lower = String::new();
    let mut result = Ok(());
    let mut checked = skip == 0 && line == 0;
    let mut stopped = false;
    let limited = ws.visit_with_coverage(10000, true, |path, file, len| {
        let step = (|| -> Result<bool> {
            check(ws, w.key, cancel)?;
            if len > budget {
                stopped = true;
                return Ok(false);
            }
            budget -= len;
            let (bytes, sha, next) = read_source(file, len, &path, &prefix)?;
            if files < skip {
                files += 1;
                prefix = next;
                if files == skip {
                    if w.data["prefix"] != prefix {
                        return Err(CHANGED);
                    }
                    checked = line == 0;
                }
                return Ok(true);
            }
            let start = if files == skip { line } else { 0 };
            if start > 0 && w.data["partial"] != next {
                return Err(CHANGED);
            }
            checked = true;
            // Verification may have been interrupted exactly at the row cap.
            // Check the partial file fingerprint, but never append the same rows twice.
            if w.data["snapshot"]["rows"].as_array().ok_or(DB)?.len() >= LIMIT {
                stopped = true;
                return Ok(false);
            }
            if let Ok(raw) = std::str::from_utf8(&bytes)
                && !raw.contains('\0')
            {
                let n = w.data["snapshot"]["scanned"].as_u64().ok_or(DB)?;
                if start == 0 {
                    w.data["snapshot"]["scanned"] = json!(n + 1)
                }
                for (i, text) in raw.lines().enumerate().skip(start as usize) {
                    if cancel.load(Ordering::Acquire) {
                        return Err(STOP);
                    }
                    fold_into(text, &mut lower);
                    if let Some(offset) = lower.find(needle) {
                        let rows = w.data["snapshot"]["rows"].as_array_mut().ok_or(DB)?;
                        rows.push(json!({"path":path,"line":i+1,"offset":offset,"sha256":sha}));
                        stopped = rows.len() == LIMIT;
                    }
                    if stopped || pause.load(Ordering::Acquire) || (i + 1) % 8192 == 0 {
                        w.data["line"] = json!(i + 1);
                        w.data["partial"] = json!(next);
                        if stopped || pause.load(Ordering::Acquire) {
                            return Ok(false);
                        }
                        w.save(db, "running", "")?;
                    }
                }
            } else {
                w.data["snapshot"]["limited"] = json!(true)
            }
            files += 1;
            prefix = next;
            w.data["line"] = json!(0);
            w.data["files"] = json!(files);
            w.data["prefix"] = json!(prefix);
            if files == 1 || files.is_multiple_of(16) {
                w.save(db, "running", "")?;
                #[cfg(test)]
                if files == 1
                    && std::env::var_os("EH_SCAN_TEST_ROOT").as_deref() == Some(ws.0.as_os_str())
                {
                    std::process::exit(73)
                }
            }
            Ok(!pause.load(Ordering::Acquire))
        })();
        match step {
            Ok(more) => more,
            Err(e) => {
                result = Err(e);
                false
            }
        }
    });
    result?;
    check(ws, w.key, cancel)?;
    if !checked {
        return Err(CHANGED);
    }
    if limited || stopped {
        w.data["snapshot"]["limited"] = json!(true)
    }
    Ok(())
}
