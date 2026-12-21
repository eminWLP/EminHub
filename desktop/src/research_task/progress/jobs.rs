//! Project-scoped history. The project revision fences all writers. A task id
//! never changes owner, including on explicit selection of an older checkpoint.
use super::*;

pub(super) fn migrate(db: &Connection) -> Result<()> {
    let tx = db.unchecked_transaction().map_err(|_| DB)?;
    let version: i64 = tx
        .query_row("PRAGMA user_version", [], |r| r.get(0))
        .map_err(|_| DB)?;
    let count: i64 = tx
        .query_row(
            "SELECT count(*) FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'",
            [],
            |r| r.get(0),
        )
        .map_err(|_| DB)?;
    if version == 0 && count > 0 {
        // Version one used an unnumbered task/event pair.
        if count != 2 {
            return Err(DB);
        }
        tx.prepare("SELECT project,version,snapshot FROM task")
            .map_err(|_| DB)?;
        tx.prepare("SELECT project,version,hits FROM event")
            .map_err(|_| DB)?;
    }
    if version == 3 {
        tx.prepare(
            "SELECT id,project,rev,state,cursor,snapshot,result_version,provider,updated FROM jobs",
        )
        .map_err(|_| DB)?;
        let trigger:bool=tx.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_schema WHERE type='trigger' AND name='keep_scope' AND tbl_name='jobs')",[],|r|r.get(0)).map_err(|_|DB)?;
        if !trigger {
            return Err(DB);
        }
    }
    if version == 3 {
        return tx.commit().map_err(|_| DB);
    }
    if !matches!(version, 0 | 2) {
        return Err(DB);
    }
    tx.execute_batch("
 CREATE TABLE IF NOT EXISTS task(project TEXT PRIMARY KEY, version INTEGER NOT NULL, snapshot TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS event(project TEXT NOT NULL, version INTEGER NOT NULL, hits INTEGER NOT NULL,
 created INTEGER DEFAULT(unixepoch()), PRIMARY KEY(project,version));
 CREATE TABLE IF NOT EXISTS work(project TEXT PRIMARY KEY,rev INTEGER NOT NULL,state TEXT NOT NULL,cursor TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS history(project TEXT NOT NULL,rev INTEGER NOT NULL,state TEXT NOT NULL,files INTEGER NOT NULL,created INTEGER DEFAULT(unixepoch()),PRIMARY KEY(project,rev));
 CREATE TABLE jobs(id TEXT PRIMARY KEY NOT NULL, project TEXT NOT NULL, rev INTEGER NOT NULL, state TEXT NOT NULL, cursor TEXT NOT NULL,
 snapshot TEXT, result_version INTEGER, provider TEXT NOT NULL DEFAULT 'local.text', updated INTEGER NOT NULL DEFAULT(unixepoch()), UNIQUE(project,rev));
 CREATE TRIGGER keep_scope BEFORE UPDATE OF project,id ON jobs BEGIN SELECT RAISE(ABORT,'immutable scope'); END;
 ALTER TABLE history ADD COLUMN job_id TEXT;
 INSERT INTO jobs(id,project,rev,state,cursor,snapshot,result_version)
 SELECT lower(hex(randomblob(16))),t.project,CASE WHEN w.state='completed' THEN w.rev ELSE 0 END,
 'completed',CASE WHEN w.state='completed' THEN w.cursor ELSE '{}' END,t.snapshot,t.version
 FROM task t LEFT JOIN work w ON w.project=t.project;
 INSERT INTO jobs(id,project,rev,state,cursor)
 SELECT lower(hex(randomblob(16))),project,rev,state,cursor FROM work WHERE state!='completed';
 PRAGMA user_version=3;").map_err(|_|DB)?;
    tx.commit().map_err(|_| DB)
}

pub(super) fn save(
    tx: &rusqlite::Transaction,
    w: &Work,
    rev: i64,
    state: &str,
    durable: &str,
) -> Result<()> {
    let result = if state == "completed" {
        Some(w.data["snapshot"].to_string())
    } else {
        None
    };
    let version = result.as_ref().map(|_| w.version + 1);
    let n=tx.execute("INSERT INTO jobs(id,project,rev,state,cursor,snapshot,result_version,provider)
 VALUES(?1,?2,?3,?4,?5,?6,?7,?8)
 ON CONFLICT(id) DO UPDATE SET rev=excluded.rev,state=excluded.state,cursor=excluded.cursor,
 snapshot=excluded.snapshot,result_version=excluded.result_version,updated=unixepoch()
 WHERE jobs.project=excluded.project AND jobs.rev<excluded.rev AND jobs.state NOT IN ('completed','cancelled','failed','uncertain')",
 params![w.id,w.key,rev,state,durable,result,version,w.data["kind"].as_str().unwrap_or("local.text")]).map_err(|_|DB)?;
    if n != 1 {
        return Err(OLD);
    }
    Ok(())
}

pub(super) fn select(db: &Connection, w: &mut Work, id: &str) -> Result<Option<(i64, Value)>> {
    let (state, cursor, version, snap): (String, String, Option<i64>, Option<String>) = db
        .query_row(
            "SELECT state,cursor,result_version,snapshot FROM jobs WHERE project=?1 AND id=?2",
            params![w.key, id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
        )
        .optional()
        .map_err(|_| DB)?
        .ok_or(SCOPE)?;
    w.id = id.to_string();
    w.state = state;
    w.data = serde_json::from_str(&cursor).map_err(|_| DB)?;
    match (version, snap) {
        (Some(v), Some(s)) => Ok(Some((v, serde_json::from_str(&s).map_err(|_| DB)?))),
        (None, None) => Ok(None),
        _ => Err(DB),
    }
}

pub(super) struct Page<'a> {
    before: i64,
    filter: &'a str,
}
impl<'a> Page<'a> {
    pub(super) fn parse(cmd: &'a Value) -> Result<Self> {
        let before = match cmd.get("before") {
            None => i64::MAX,
            Some(v) => v.as_i64().filter(|n| *n > 0).ok_or(SCOPE)?,
        };
        let filter = match cmd.get("filter") {
            None => "",
            Some(v) => v.as_str().ok_or(SCOPE)?,
        };
        if !matches!(
            filter,
            "" | "paused"
                | "completed"
                | "cancelled"
                | "failed"
                | "uncertain"
                | "waiting_approval"
                | "waiting_resource"
        ) {
            return Err(SCOPE);
        }
        Ok(Self { before, filter })
    }
}
pub(super) fn response(
    db: &Connection,
    w: &Work,
    version: i64,
    snap: Value,
    action: &str,
    page: Page,
) -> Result<(i64, Value, Value)> {
    let mut stmt=db.prepare("SELECT id,state,rev,updated,provider,result_version FROM jobs WHERE project=?1 AND rev<?2 AND (?3='' OR state=?3) ORDER BY rev DESC LIMIT 21").map_err(|_|DB)?;
    let mut list=stmt.query_map(params![w.key,page.before,page.filter],|r|Ok(json!({"id":r.get::<_,String>(0)?,"state":r.get::<_,String>(1)?,"rev":r.get::<_,i64>(2)?,
 "updated":r.get::<_,i64>(3)?,"provider":r.get::<_,String>(4)?,"result":r.get::<_,Option<i64>>(5)?}))).map_err(|_|DB)?
 .collect::<rusqlite::Result<Vec<_>>>().map_err(|_|DB)?;
    let mut p = w.summary();
    p["job"] = json!(w.id);
    p["plan"] = w.data["kind"].clone();
    p["parent"] = w.data["parent"].clone();
    if list.len() > 20 {
        list.pop();
        p["nextBefore"] = list[19]["rev"].clone();
    }
    p["active"]=json!(db.query_row("SELECT id FROM jobs WHERE project=?1 AND state IN ('running','verifying') ORDER BY rev DESC LIMIT 1",[w.key],|r|r.get::<_,String>(0)).optional().map_err(|_|DB)?);
    p["jobs"] = json!(list);
    p["operation"] = json!(action);
    p["provider"] = if w.data["kind"].is_string() {
        json!("local.studio")
    } else {
        json!(crate::decision::SEARCH.id)
    };
    Ok((version, snap, p))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, sync::Barrier};
    fn action(
        ws: &Workspace,
        b: &Path,
        prev: &Value,
        op: &str,
        id: &str,
        q: &str,
        pause: bool,
    ) -> Result<Value> {
        controlled(
            ws,
            b,
            &json!({"projectKey":ws.project_key()?,"action":op,"revision":prev["progress"]["revision"],"version":prev["version"],"query":q,"job":id}),
            &AtomicBool::new(false),
            &AtomicBool::new(pause),
        )
    }
    fn project(b: &Path, n: &str) -> Workspace {
        let dir = b.join(n);
        fs::create_dir(&dir).unwrap();
        fs::write(dir.join("same.txt"), "bir\niki\nüç").unwrap();
        Workspace::new(&dir).unwrap()
    }
    #[test]
    fn production_dependency_pause_stale_cancel_and_reopen() {
        let tmp = tempfile::tempdir().unwrap();
        let b = tmp.path();
        let ws = project(b, "alpha");
        let root = action(&ws, b, &Value::Null, "load", "", "", false).unwrap();
        let scan = action(&ws, b, &root, "scan", "", "bir", false).unwrap();
        let run = |prior: &Value, op: &str, indices: Value, pause: bool| {
            controlled(
                &ws,
                b,
                &json!({"projectKey":ws.project_key().unwrap(),"action":op,"job":prior["progress"]["job"],"kind":"report","indices":indices,"revision":prior["progress"]["revision"],"version":prior["version"]}),
                &AtomicBool::new(false),
                &AtomicBool::new(pause),
            )
        };
        assert!(run(&scan, "prepare", json!([0, 0]), false).is_err());
        assert!(run(&scan, "prepare", json!([4]), false).is_err());
        let plan = run(&scan, "prepare", json!([0]), false).unwrap();
        assert_eq!(plan["progress"]["state"], "paused");
        assert_eq!(plan["progress"]["parent"], scan["progress"]["job"]);
        assert_eq!(run(&scan, "prepare", json!([0]), false), Err(OLD));
        let paused = run(&plan, "finish", json!([]), true).unwrap();
        assert_eq!(paused["progress"]["files"], 1);
        let reopened = run(&paused, "load", json!([]), false).unwrap();
        let done = run(&reopened, "finish", json!([]), false).unwrap();
        assert_eq!(done["outputs"].as_array().unwrap().len(), 3);
        let parent = run(&scan, "load", json!([]), false).unwrap();
        let plan = run(&parent, "prepare", json!([0]), false).unwrap();
        let cancelled = run(&plan, "cancel", json!([]), false).unwrap();
        assert!(run(&cancelled, "finish", json!([]), false).is_err());
        let parent = run(&scan, "load", json!([]), false).unwrap();
        let pending = run(&parent, "prepare", json!([0]), false).unwrap();
        fs::write(ws.0.join("same.txt"), "changed").unwrap();
        let failed = run(&pending, "finish", json!([]), false).unwrap();
        assert_eq!(failed["progress"]["state"], "failed");
        assert_eq!(
            run(&done, "load", json!([]), false).unwrap()["outputs"],
            json!([])
        );
    }
    #[test]
    fn history_window_is_scoped_and_bounded() {
        let tmp = tempfile::tempdir().unwrap();
        let db = connect(tmp.path()).unwrap();
        for rev in 0..24 {
            db.execute(
                "INSERT INTO jobs(id,project,rev,state,cursor) VALUES(?1,'a',?2,'paused','{}')",
                params![rev.to_string(), rev],
            )
            .unwrap();
        }
        let w = Work::read(&db, "a", 0).unwrap();
        let fetch = |cmd: &Value| {
            response(&db, &w, 0, json!({}), "load", Page::parse(cmd).unwrap())
                .unwrap()
                .2
        };
        let a = fetch(&json!({}));
        assert_eq!(a["jobs"].as_array().unwrap().len(), 20);
        let b = fetch(&json!({"before":a["nextBefore"],"filter":"paused"}));
        assert_eq!(b["jobs"].as_array().unwrap().len(), 4);
        assert_eq!(b["jobs"][3]["rev"], 0);
        assert_eq!(fetch(&json!({"filter":"completed"}))["jobs"], json!([]));
        assert!(Page::parse(&json!({"filter":"approved"})).is_err());
        assert!(Page::parse(&json!({"before":-2})).is_err());
    }
    #[test]
    fn independent_history_and_resume() {
        let tmp = tempfile::tempdir().unwrap();
        let b = tmp.path();
        let w = project(b, "a");
        let other = project(b, "b");
        let initial = action(&w, b, &Value::Null, "load", "", "", false).unwrap();
        let a = action(&w, b, &initial, "scan", "", "bir", true).unwrap();
        let aid = a["progress"]["job"].as_str().unwrap();
        let second = action(&w, b, &a, "scan", "", "iki", false).unwrap();
        let bid = second["progress"]["job"].as_str().unwrap();
        assert_ne!(aid, bid);
        assert_eq!(action(&other, b, &a, "load", aid, "", false), Err(SCOPE));
        assert_eq!(action(&w, b, &a, "resume", aid, "bir", false), Err(OLD));
        let loaded = action(&w, b, &second, "load", aid, "", false).unwrap();
        assert_eq!(loaded["rows"], json!([]));
        let done = action(&w, b, &loaded, "resume", aid, "bir", false).unwrap();
        assert_eq!(done["rows"][0]["line"], 1);
        let old = action(&w, b, &done, "load", bid, "", false).unwrap();
        assert_eq!(old["rows"][0]["line"], 2);
        assert_eq!(old["progress"]["jobs"].as_array().unwrap().len(), 2);
        assert_eq!(old["progress"]["resultVersion"], 1);
        fs::write(w.0.join("same.txt"), "changed").unwrap();
        assert_eq!(
            action(&w, b, &old, "load", bid, "", false).unwrap()["rows"][0]["status"],
            "changed"
        );
        let db = connect(b).unwrap();
        assert!(
            db.execute("UPDATE jobs SET project='elsewhere'", [])
                .is_err()
        );
        assert_eq!(
            db.query_row(
                "SELECT count(*) FROM history WHERE job_id IS NULL",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            0
        );
    }
    #[test]
    fn two_jobs_compete_then_cancel_independently() {
        let tmp = tempfile::tempdir().unwrap();
        let b = tmp.path();
        let w = project(b, "a");
        let initial = action(&w, b, &Value::Null, "load", "", "", false).unwrap();
        let a = action(&w, b, &initial, "scan", "", "bir", true).unwrap();
        let c = action(&w, b, &a, "scan", "", "iki", true).unwrap();
        let ids = [
            a["progress"]["job"].as_str().unwrap(),
            c["progress"]["job"].as_str().unwrap(),
        ];
        let gate = Barrier::new(2);
        let results = std::thread::scope(|scope| {
            let workers = ids.map(|id| {
                let (w, c, gate) = (&w, &c, &gate);
                scope.spawn(move || {
                    gate.wait();
                    action(w, b, c, "cancel", id, "", false)
                })
            });
            workers.map(|h| h.join().unwrap())
        });
        let loser = results.iter().position(|r| r == &Err(OLD)).unwrap();
        let winner = results[1 - loser].as_ref().unwrap();
        assert_eq!(
            action(&w, b, winner, "resume", ids[1 - loser], "bir", false),
            Err(INVALID)
        );
        assert_eq!(
            action(&w, b, winner, "load", ids[loser], "", false).unwrap()["progress"]["state"],
            "paused"
        );
    }
    #[test]
    fn v2_migration_preserves_both_checkpoint_and_previous_result() {
        let db = Connection::open_in_memory().unwrap();
        db.execute_batch(
            "CREATE TABLE task(project TEXT PRIMARY KEY,version INTEGER,snapshot TEXT);
 CREATE TABLE work(project TEXT PRIMARY KEY,rev INTEGER,state TEXT,cursor TEXT);
 INSERT INTO task VALUES('A',2,'{}');
 INSERT INTO work VALUES('A',5,'paused','{}');
 PRAGMA user_version=2;",
        )
        .unwrap();
        migrate(&db).unwrap();
        migrate(&db).unwrap();
        assert_eq!(
            db.query_row("SELECT count(*) FROM jobs WHERE project='A'", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            2
        );
        assert_eq!(Work::read(&db, "A", 2).unwrap().state, "paused");
        assert_eq!(latest(&db, "A").unwrap().0, 2);
    }
    #[test]
    fn migration_rolls_back_on_error() {
        let db = Connection::open_in_memory().unwrap();
        db.execute_batch("CREATE TABLE history(job_id TEXT);PRAGMA user_version=2;")
            .unwrap();
        assert_eq!(migrate(&db), Err(DB));
        assert_eq!(
            db.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            2
        );
        assert_eq!(
            db.query_row(
                "SELECT count(*) FROM sqlite_master WHERE name='jobs'",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            0
        );
    }
}
