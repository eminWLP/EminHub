use crate::{Result, checkpoint::save_new};
use rusqlite::Connection;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, HashSet},
    io::Read,
    path::Path,
};
const BAD: &str = "Ölçüm alanları veya geçmiş kaydı geçersiz.";
fn valid(row: &Value) -> bool {
    matches!(
        row["kind"].as_str(),
        Some("mechanical" | "local" | "code" | "review" | "research" | "design")
    ) && matches!(
        row["agent"].as_str(),
        Some("local" | "codex" | "antigravity" | "opencode" | "tools")
    ) && matches!(row["period"].as_str(), Some("baseline" | "followup"))
        && row["seconds"]
            .as_f64()
            .is_some_and(|n| n > 0. && n <= 86400.)
        && row["reexplanations"].as_u64().is_some_and(|n| n <= 1000)
        && row["accepted"].is_boolean()
        && row["quota_interrupted"].is_boolean()
}
fn median(values: &[f64]) -> Option<f64> {
    let n = values.len();
    if n == 0 {
        return None;
    }
    Some((values[(n - 1) / 2] + values[n / 2]) / 2.)
}
fn period(rows: &[&Value], name: &str) -> Value {
    let mut seconds = vec![];
    let mut accepted = vec![];
    let mut interrupted = 0;
    let mut repeats = 0;
    for r in rows.iter().filter(|r| r["period"] == name) {
        let time = r["seconds"].as_f64().unwrap();
        seconds.push(time);
        if r["accepted"] == true {
            accepted.push(time)
        }
        if r["quota_interrupted"] == true {
            interrupted += 1
        }
        repeats += r["reexplanations"].as_u64().unwrap()
    }
    seconds.sort_by(f64::total_cmp);
    accepted.sort_by(f64::total_cmp);
    let n = seconds.len();
    let percent = |v: usize| (n > 0).then(|| (10000. * v as f64 / n as f64).round() / 100.);
    json!({"count":n,"accepted":accepted.len(),"median_seconds":median(&seconds),"accepted_median_seconds":median(&accepted),"acceptance_percent":percent(accepted.len()),"quota_interruptions":interrupted,"quota_interruption_percent":percent(interrupted),"reexplanations":repeats,"p95_seconds":(n>0).then(||seconds[(n*95).div_ceil(100)-1])})
}
pub fn report(rows: &[Value]) -> Result<Value> {
    let mut seen = HashSet::new();
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    if rows.len() > 1000 {
        return Err(BAD);
    }
    let db = Connection::open_in_memory().map_err(|_| BAD)?;
    for r in rows {
        let id = r["id"].as_str().ok_or(BAD)?;
        let date = r["date"].as_str().ok_or(BAD)?;
        if id.len() != 36
            || !id.bytes().enumerate().all(|(i, b)| {
                if matches!(i, 8 | 13 | 18 | 23) {
                    b == b'-'
                } else {
                    b.is_ascii_hexdigit()
                }
            })
            || !seen.insert(id.to_ascii_lowercase())
            || !valid(r)
            || r.as_object().is_none_or(|o| o.len() != 9)
            || !db
                .query_row("SELECT datetime(?) IS NOT NULL", [date], |row| {
                    row.get::<_, bool>(0)
                })
                .map_err(|_| BAD)?
        {
            return Err(BAD);
        }
        groups
            .entry(format!(
                "{}/{}",
                r["kind"].as_str().unwrap(),
                r["agent"].as_str().unwrap()
            ))
            .or_default()
            .push(r)
    }
    let periods = |items: &[&Value]| json!({"baseline":period(items,"baseline"),"followup":period(items,"followup")});
    let mut value = json!({"periods":periods(&rows.iter().collect::<Vec<_>>()),"by_kind_agent":{},"changes":{}});
    for (k, g) in groups {
        let p = periods(&g);
        let a = &p["baseline"];
        let b = &p["followup"];
        let delta = |field: &str| -> Option<f64> {
            Some(((b[field].as_f64()? - a[field].as_f64()?) * 100.).round() / 100.)
        };
        value["changes"][&k] = if a["count"] == 0 || b["count"] == 0 {
            Value::Null
        } else {
            json!({"accepted_median_seconds":delta("accepted_median_seconds"),"acceptance_percentage_points":delta("acceptance_percent"),"quota_interruption_percentage_points":delta("quota_interruption_percent")})
        };
        value["by_kind_agent"][k] = p
    }
    Ok(value)
}
pub fn load(file: &Path) -> Result<Vec<Value>> {
    let mut bytes = vec![];
    std::fs::File::open(file)
        .and_then(|f| f.take(1048577).read_to_end(&mut bytes))
        .map_err(|_| BAD)?;
    if bytes.len() > 1048576 {
        return Err(BAD);
    }
    serde_json::from_slice(&bytes).map_err(|_| BAD)
}
pub fn record(mut rows: Vec<Value>, input: &Value, dest: &Path) -> Result<Value> {
    if !valid(input) {
        return Err(BAD);
    }
    let db = Connection::open_in_memory().map_err(|_| BAD)?;
    let (id, date): (String, String) = db
        .query_row(
            "SELECT lower(hex(randomblob(16))),strftime('%Y-%m-%dT%H:%M:%fZ','now')",
            [],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .map_err(|_| BAD)?;
    let mut item = json!({"id":format!("{}-{}-{}-{}-{}",&id[..8],&id[8..12],&id[12..16],&id[16..20],&id[20..]),"date":date});
    for key in [
        "kind",
        "agent",
        "period",
        "seconds",
        "reexplanations",
        "accepted",
        "quota_interrupted",
    ] {
        item[key] = input[key].clone()
    }
    rows.push(item);
    let value = report(&rows)?;
    save_new(dest, json!(rows).to_string().as_bytes())?;
    Ok(value)
}
#[test]
fn accepts_opencode_metrics() {
    assert!(valid(
        &json!({"kind":"code","agent":"opencode","period":"baseline","seconds":2,"reexplanations":0,"accepted":true,"quota_interrupted":false})
    ));
}

#[test]
fn missing_acceptance_and_duplicate_log() {
    let d = tempfile::tempdir().unwrap();
    let file = d.path().join("log.json");
    let mut item = json!({"kind":"code","agent":"codex","period":"baseline","seconds":50,"reexplanations":0,"accepted":false,"quota_interrupted":true,"goal":"private"});
    record(vec![], &item, &file).unwrap();
    let mut rows = load(&file).unwrap();
    assert!(rows[0].get("goal").is_none());
    rows.push(rows[0].clone());
    assert!(report(&rows).is_err());
    item["period"] = json!("followup");
    item["accepted"] = json!(true);
    item["quota_interrupted"] = json!(false);
    let view = record(load(&file).unwrap(), &item, &d.path().join("two.json")).unwrap();
    assert!(view["changes"]["code/codex"]["accepted_median_seconds"].is_null());
    assert_eq!(
        view["changes"]["code/codex"]["acceptance_percentage_points"],
        100.0
    )
}
