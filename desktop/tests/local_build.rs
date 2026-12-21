use eminhub_desktop::{edit::Plan, workspace::Workspace};
use std::{fs, process::Command};
#[test]
fn delivered_summary_compiles_and_preserves_existing_file() {
    use eminhub_desktop::delivery::{outputs, save};
    use serde_json::json;
    let root = tempfile::tempdir().unwrap();
    let data = json!({"kind":"code","rows":[{"status":"current","path":"input.txt","line":7,"excerpt":"possible code","sha256":"h"}]});
    let out = outputs(&data).unwrap();
    let path = root.path().join("summary.rs");
    let bytes = out[0]["text"].as_str().unwrap().as_bytes();
    save(&path, "summary.rs", bytes).unwrap();
    assert!(save(&path, "summary.rs", b"replacement").is_err());
    assert_eq!(fs::read(&path).unwrap(), bytes);
    let bin = root.path().join("summary.exe");
    assert!(
        Command::new("rustc")
            .arg(&path)
            .arg("-o")
            .arg(&bin)
            .status()
            .unwrap()
            .success()
    );
    let result = Command::new(bin).output().unwrap();
    assert!(result.status.success());
    assert_eq!(result.stdout, b"1 matches, first line 7\n");
}
#[test]
fn red_green_undo() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("örnek");
    fs::create_dir(&root).unwrap();
    let path = root.join("main.rs");
    let original = "// user change\nfn main(){let sum=2*3;assert_eq!(sum,5);println!(\"{sum}\");}";
    fs::write(&path, original).unwrap();
    let ws = Workspace::new(&root).unwrap();
    let build = || {
        let bin = tmp.path().join("app.exe");
        assert!(
            Command::new("rustc")
                .arg(&path)
                .arg("-o")
                .arg(&bin)
                .status()
                .unwrap()
                .success()
        );
        Command::new(bin).output().unwrap()
    };
    assert!(!build().status.success());
    let plan = Plan::replace(&ws, &["main.rs"], "2*3", "2+3").unwrap();
    assert_eq!(plan.preview()["files"][0]["before"], original);
    let journal = tmp.path().join("change.json");
    plan.apply(&ws, &journal).unwrap();
    let out = build();
    assert!(out.status.success());
    assert_eq!(out.stdout, b"5\n");
    assert!(
        fs::read_to_string(&path)
            .unwrap()
            .starts_with("// user change")
    );
    Plan::undo(&ws, &journal)
        .unwrap()
        .apply(&ws, &tmp.path().join("undo.json"))
        .unwrap();
    assert_eq!(fs::read_to_string(path).unwrap(), original);
}
