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
