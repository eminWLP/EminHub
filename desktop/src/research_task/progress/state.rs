use super::*;

// Unknown external effects have no retry edge. Reconciliation is outside this local runner.
pub(super) fn allowed(old: &str, next: &str) -> bool {
    matches!(
        (old, next),
        ("none" | "completed" | "failed" | "cancelled", "ready")
            | (
                "ready",
                "running" | "waiting_approval" | "waiting_resource" | "cancelled" | "failed"
            )
            | (
                "waiting_approval" | "waiting_resource",
                "ready" | "cancelled" | "failed"
            )
            | (
                "running",
                "running"
                    | "paused"
                    | "verifying"
                    | "failed"
                    | "cancelled"
                    | "uncertain"
                    | "waiting_resource"
                    | "waiting_approval"
            )
            | ("paused", "running" | "cancelled" | "failed")
            | (
                "verifying",
                "completed" | "paused" | "failed" | "cancelled" | "uncertain"
            )
    )
}

pub(super) struct Work<'a> {
    pub(super) notify: Option<&'a dyn Fn(Value)>,
    pub(super) key: &'a str,
    pub(super) id: String,
    pub(super) rev: i64,
    pub(super) state: String,
    pub(super) data: Value,
    pub(super) version: i64,
}
impl<'a> Work<'a> {
    pub(super) fn read(db: &Connection, key: &'a str, version: i64) -> Result<Self> {
        let row = db
            .query_row(
                "SELECT rev,state,cursor FROM work WHERE project=?1",
                [key],
                |r| Ok((r.get(0)?, r.get::<_, String>(1)?, r.get::<_, String>(2)?)),
            )
            .optional()
            .map_err(|_| DB)?;
        let (rev, state, data) = match row {
            Some((r, s, d)) => (r, s, serde_json::from_str(&d).map_err(|_| DB)?),
            None => (
                0,
                if version > 0 { "completed" } else { "none" }.into(),
                json!({}),
            ),
        };
        let id = db
            .query_row(
                "SELECT id FROM jobs WHERE project=?1 ORDER BY rev DESC LIMIT 1",
                [key],
                |r| r.get(0),
            )
            .optional()
            .map_err(|_| DB)?
            .unwrap_or_default();
        Ok(Self {
            notify: None,
            key,
            id,
            rev,
            state,
            data,
            version,
        })
    }
    pub(super) fn save(&mut self, db: &mut Connection, state: &str, reason: &str) -> Result<()> {
        if !allowed(&self.state, state) {
            return Err(INVALID);
        }
        if state == "ready"
            && !matches!(self.state.as_str(), "waiting_approval" | "waiting_resource")
        {
            self.id = db
                .query_row("SELECT lower(hex(randomblob(16)))", [], |r| r.get(0))
                .map_err(|_| DB)?;
        }
        let rev = self.rev.checked_add(1).ok_or(DB)?;
        let tx = db
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(|_| DB)?;
        self.data["reason"] = json!(reason);
        let files = self.data["files"].as_i64().unwrap_or(0);
        let durable = if matches!(state, "completed" | "cancelled" | "failed") {
            json!({"files":files,"line":self.data["line"],"reason":reason,
                "resumed":self.data["resumed"],"kind":self.data["kind"],"parent":self.data["parent"]})
            .to_string()
        } else {
            self.data.to_string()
        };
        let count=tx.execute("INSERT INTO work(project,rev,state,cursor) VALUES(?1,?2,?3,?4)
 ON CONFLICT(project) DO UPDATE SET rev=excluded.rev,state=excluded.state,cursor=excluded.cursor WHERE work.rev=?5",
 params![self.key,rev,state,durable,self.rev]).map_err(|_|DB)?;
        if count != 1 {
            return Err(OLD);
        }
        jobs::save(&tx, self, rev, state, &durable)?;
        tx.execute(
            "INSERT INTO history(project,rev,state,files,job_id) VALUES(?1,?2,?3,?4,?5)",
            params![self.key, rev, state, files, self.id],
        )
        .map_err(|_| DB)?;
        if state == "completed" {
            let snap = &self.data["snapshot"];
            publish(
                &tx,
                self.key,
                self.version,
                snap,
                snap["rows"].as_array().ok_or(DB)?.len() as i64,
            )?;
        }
        tx.commit().map_err(|_| DB)?;
        self.rev = rev;
        self.state = state.to_owned();
        if let Some(notify) = self.notify
            && matches!(state, "running" | "verifying")
        {
            notify(json!({"job":self.id,"state":state,"files":files,"line":self.data["line"]}));
        }
        Ok(())
    }
    pub(super) fn summary(&self) -> Value {
        json!({"state":self.state,"revision":self.rev,"files":self.data["files"].as_u64().unwrap_or(0),
 "line":self.data["line"].as_u64().unwrap_or(0),"reason":self.data["reason"],"resumed":self.data["resumed"].as_u64().unwrap_or(0)})
    }
}

// A Windows file lock is released by the OS on process exit. Readers never
// turn another live writer's checkpoint into a paused task.
pub(super) fn lock(db: &Connection, key: &str) -> Result<File> {
    let path = Path::new(db.path().ok_or(DB)?).with_file_name(format!("{key}.lock"));
    let f = match File::options()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(f) => f,
        Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
            checked_file(&path, false, 0).map_err(|_| DB)?.0
        }
        Err(_) => return Err(DB),
    };
    f.try_lock().map_err(|e| match e {
        std::fs::TryLockError::WouldBlock => OLD,
        _ => DB,
    })?;
    Ok(f)
}
