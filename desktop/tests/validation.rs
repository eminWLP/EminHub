use eminhub_desktop::{semantic, workspace::Workspace};
use serde_json::{Value, json};
use std::{path::Path, time::Instant};

#[test]
fn search_status_reports_truncated_results() {
    let dir = tempfile::tempdir().unwrap();
    std::fs::write(dir.path().join("a.md"), "ışık\n".repeat(21)).unwrap();
    let call = |command| {
        let output = std::process::Command::new(env!("CARGO_BIN_EXE_eminhub-cli"))
            .arg(command)
            .arg(dir.path())
            .arg("ışık")
            .output()
            .unwrap();
        assert!(output.status.success());
        serde_json::from_slice::<Value>(&output.stdout).unwrap()
    };
    let plain = call("search-status");
    assert_eq!(plain["searchLimited"], true);
    assert_eq!(plain["rows"].as_array().unwrap().len(), 20);
    let ranked = call("ranked-status");
    assert_eq!(ranked["searchLimited"], true);
    assert_eq!(ranked["rows"].as_array().unwrap().len(), 20);
    assert!(call("ranked").is_array());
    std::fs::write(dir.path().join("a.md"), "ışık\n".repeat(20)).unwrap();
    assert_eq!(call("ranked-status")["searchLimited"], false);
}
#[test]
fn turkish_validation() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../benchmarks/validation_workspace");
    let ws = Workspace::new(&root).unwrap();
    let cases: Vec<Value> =
        serde_json::from_str(include_str!("../../benchmarks/cases-validation-v2.json")).unwrap();
    assert_eq!(cases.len(), 60);
    let tmp = tempfile::tempdir().unwrap();
    let db = tmp.path().join("validation.db");
    let model = std::env::var("EMINHUB_VALIDATION_MODEL").ok();
    if let Some(name) = &model {
        semantic::build(&ws, &db, name).unwrap();
    }
    for hybrid in [false, true] {
        if hybrid && model.is_none() {
            break;
        }
        let mut recall = 0.;
        let mut lines = 0.;
        let mut rr = 0.;
        let mut misses = 0;
        let mut total = 0.;
        let mut latency = vec![];
        for case in &cases {
            let text = case["query"].as_str().unwrap();
            let start = Instant::now();
            let mut result = if hybrid {
                semantic::query(&ws, &db, model.as_ref().unwrap(), text, true).unwrap()
            } else {
                ws.search(text, 5, true).unwrap()
            };
            latency.push(start.elapsed().as_micros());
            result.truncate(5);
            let expected = case["expected"].as_array().unwrap();
            if expected.is_empty() {
                if !result.is_empty() {
                    misses += 1
                }
                continue;
            }
            total += 1.;
            let mut hit = 0;
            let mut annotated = 0;
            for file in expected {
                if result.iter().any(|r| r["path"] == *file) {
                    hit += 1
                }
                let range = &case["expected_lines"][file.as_str().unwrap()];
                if result.iter().any(|r| {
                    r["path"] == *file
                        && r["line"].as_u64() >= range[0].as_u64()
                        && r["line"].as_u64() <= range[1].as_u64()
                }) {
                    annotated += 1
                }
            }
            if let Some(i) = result.iter().position(|r| expected.contains(&r["path"])) {
                rr += 1. / (i + 1) as f64
            }
            recall += hit as f64 / expected.len() as f64;
            lines += annotated as f64 / expected.len() as f64;
        }
        latency.sort();
        assert_eq!(total, 50.);
        println!(
            "{}",
            json!({"hybrid":hybrid,"recall_at_5":recall/total,"line_recall_at_5":lines/total,"mrr_at_5":rr/total,"false_hits":misses,"p95_us":latency[56]})
        );
    }
}
