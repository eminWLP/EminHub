// Standalone offline child. It has no references to any provider or user paths.
fn main() {
    let mut input = String::new();
    std::io::Read::read_to_string(&mut std::io::stdin(), &mut input).unwrap();
    assert!(input.contains("red\nblue\ngreen"));
    match std::env::args().nth(1).unwrap().as_str() {
        "tree" => {
            let mut child = std::process::Command::new(std::env::current_exe().unwrap())
                .arg("hang")
                .stdin(std::process::Stdio::piped())
                .spawn()
                .unwrap();
            std::io::Write::write_all(&mut child.stdin.take().unwrap(), input.as_bytes()).unwrap();
            child.wait().unwrap();
        }
        "hang" => std::thread::sleep(std::time::Duration::from_secs(15)),
        "exit" => std::process::exit(9),
        _ => print!("{}", std::env::args().nth(2).unwrap()),
    }
}
