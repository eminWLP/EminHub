use eminhub_desktop::workspace::Workspace;
use std::{fs, process::Command};
#[test]
#[ignore = "requires Windows link creation privileges; mandatory in release CI"]
fn hardlinks_are_rejected() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("work");
    fs::create_dir(&root).unwrap();
    let private = d.path().join("private.txt");
    fs::write(&private, "outside").unwrap();
    fs::hard_link(private, root.join("linked.txt"))
        .expect("NTFS hard link required for release verification");
    assert!(Workspace::new(&root).unwrap().read("linked.txt").is_err());
}
#[test]
#[ignore = "requires Windows link creation privileges; mandatory in release CI"]
fn junction_substitution_after_review() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("work");
    let child = root.join("docs");
    let outside = d.path().join("outside");
    fs::create_dir_all(&child).unwrap();
    fs::create_dir(&outside).unwrap();
    fs::write(child.join("a.txt"), "before").unwrap();
    fs::write(outside.join("a.txt"), "private").unwrap();
    let ws = Workspace::new(&root).unwrap();
    assert_eq!(ws.read("docs/a.txt").unwrap(), "before");
    fs::rename(&child, root.join("original")).unwrap();
    let result=Command::new("powershell.exe").args(["-NoProfile","-NonInteractive","-Command","New-Item -ItemType Junction -Path $env:EH_TEST_LINK -Target $env:EH_TEST_TARGET -ErrorAction Stop | Out-Null"]).env("EH_TEST_LINK",&child).env("EH_TEST_TARGET",&outside).status().unwrap();
    assert!(
        result.success(),
        "NTFS junction required for release verification"
    );
    assert!(ws.read("docs/a.txt").is_err());
    assert_eq!(
        fs::read_to_string(outside.join("a.txt")).unwrap(),
        "private"
    );
}

#[test]
fn concurrent_parent_replacement_invalidates_old_evidence() {
    let temp = tempfile::tempdir().unwrap();
    let project = temp.path().join("work");
    let folder = project.join("docs");
    fs::create_dir_all(&folder).unwrap();
    fs::write(folder.join("a.md"), "before").unwrap();
    let ws = Workspace::new(&project).unwrap();
    let key = ws.project_key().unwrap();
    let read = |action: &str| {
        eminhub_desktop::research_task::run(&ws,temp.path(),
        &serde_json::json!({"action":action,"version":0,"revision":0,"query":"before","projectKey":key}),
        &std::sync::atomic::AtomicBool::new(false)).unwrap()
    };
    assert_eq!(read("scan")["rows"][0]["status"], "current");
    std::thread::scope(|scope| {
        let worker = scope.spawn(|| {
            for i in 0..30 {
                // Windows can deny a directory rename while the reader holds a child open.
                let saved = project.join(format!("saved-{i}"));
                let start = std::time::Instant::now();
                while let Err(err) = fs::rename(&folder, &saved) {
                    if err.raw_os_error() != Some(5) || start.elapsed().as_secs() >= 1 {
                        panic!("Could not replace test folder: {err}");
                    }
                    std::thread::sleep(std::time::Duration::from_millis(1));
                }
                fs::create_dir(&folder).unwrap();
                fs::write(folder.join("a.md"), "other").unwrap();
            }
        });
        for _ in 0..30 {
            if let Ok(text) = ws.read("docs/a.md") {
                assert!(text == "before" || text == "other" || text.is_empty())
            }
        }
        worker.join().unwrap();
    });
    let new = read("load");
    assert_eq!(new["rows"][0]["status"], "changed");
    assert_eq!(new["rows"][0]["excerpt"], "");
}
