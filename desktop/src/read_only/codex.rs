//! No general prompt, arbitrary CLI flag, credential or user project enters this probe.
use super::*;
use serde_json::{Value, json};
use std::{
    io::{BufRead, BufReader, Read, Write},
    os::windows::{
        io::{AsRawHandle, FromRawHandle, OwnedHandle},
        process::CommandExt,
    },
    path::Path,
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError},
    },
};
use windows_sys::Win32::System::JobObjects::*;
const INPUT: &str = "red\nblue\ngreen";
const PROJECT: &str = "synthetic-color";
pub const JSONL_VERSION: &str = "codex-cli 0.142.0";
const MAX: u64 = 65536;

pub fn fixture() -> Value {
    let hash = crate::digest(INPUT.as_bytes());
    json!({"project":PROJECT,"input":INPUT,"expected":{"project":PROJECT,"source_hash":hash,"line":2}})
}
fn classify(v: &Value) -> Error {
    let code = v["error"]["code"]
        .as_str()
        .or_else(|| v["code"].as_str())
        .unwrap_or_default();
    let message = v["error"]["message"]
        .as_str()
        .or_else(|| v["message"].as_str())
        .unwrap_or_default()
        .to_ascii_lowercase();
    match code {
        "rate_limit_exceeded" | "usage_limit_reached" | "insufficient_quota" => Error::Quota,
        "unauthorized" | "invalid_session" | "token_expired" => Error::Session,
        _ if ["usage limit", "rate limit", "quota exceeded"]
            .iter()
            .any(|s| message.contains(s)) =>
        {
            Error::Quota
        }
        _ if [
            "unauthorized",
            "please log in",
            "session expired",
            "sign in again",
        ]
        .iter()
        .any(|s| message.contains(s)) =>
        {
            Error::Session
        }
        _ => Error::Interrupted,
    }
}
fn decode(line: &[u8]) -> Result<Event, Error> {
    let v: Value = serde_json::from_slice(line).map_err(|_| Error::Schema)?;
    match v["type"].as_str() {
        Some("thread.started") if v["thread_id"].as_str().is_some_and(|s| !s.is_empty()) => {
            Ok(Event::ThreadStarted)
        }
        Some("turn.started") => Ok(Event::TurnStarted),
        Some("turn.completed") if v["usage"].is_object() => Ok(Event::TurnCompleted),
        Some("error" | "turn.failed") => Err(classify(&v)),
        Some("item.completed") if v["item"]["type"] == "agent_message" => {
            let text = v["item"]["text"].as_str().ok_or(Error::Schema)?;
            let e: Value = serde_json::from_str(text).map_err(|_| Error::Schema)?;
            if e.as_object().is_none_or(|o| o.len() != 3) {
                return Err(Error::Schema);
            }
            Ok(Event::Evidence {
                project: e["project"].as_str().ok_or(Error::Schema)?.into(),
                source_hash: e["source_hash"].as_str().ok_or(Error::Schema)?.into(),
                line: e["line"].as_u64().ok_or(Error::Schema)?,
            })
        }
        _ => Err(Error::Schema),
    }
}

struct Job(OwnedHandle);
impl Job {
    fn new() -> Result<Self, Error> {
        // The handle is private and owned until the last process is reaped.
        unsafe {
            let h = CreateJobObjectW(std::ptr::null(), std::ptr::null());
            if h.is_null() {
                return Err(Error::Process);
            }
            let job = Self(OwnedHandle::from_raw_handle(h));
            let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
            limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            if SetInformationJobObject(
                h,
                JobObjectExtendedLimitInformation,
                (&limits as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
                std::mem::size_of_val(&limits) as u32,
            ) == 0
            {
                return Err(Error::Process);
            }
            Ok(job)
        }
    }
    fn attach(&self, c: &Child) -> bool {
        unsafe { AssignProcessToJobObject(self.0.as_raw_handle(), c.as_raw_handle()) != 0 }
    }
    fn stop(&self) {
        unsafe {
            TerminateJobObject(self.0.as_raw_handle(), 1);
        }
    }
    fn empty(&self) -> bool {
        unsafe {
            let mut info: JOBOBJECT_BASIC_ACCOUNTING_INFORMATION = std::mem::zeroed();
            let ok = QueryInformationJobObject(
                self.0.as_raw_handle(),
                JobObjectBasicAccountingInformation,
                (&mut info as *mut JOBOBJECT_BASIC_ACCOUNTING_INFORMATION).cast(),
                std::mem::size_of_val(&info) as u32,
                std::ptr::null_mut(),
            );
            ok != 0 && info.ActiveProcesses == 0
        }
    }
}

struct Exec<'a> {
    command: Command,
    child: Option<Child>,
    job: Job,
    events: Option<Receiver<Result<Event, Error>>>,
    cancelled: &'a AtomicBool,
    closed: bool,
}
impl Exec<'_> {
    fn finish(&mut self, force: bool, deadline: Instant) -> Result<(), Error> {
        if self.closed {
            return Ok(());
        }
        let Some(child) = self.child.as_mut() else {
            return Ok(());
        };
        if force {
            self.job.stop();
            let _ = child.kill();
        }
        loop {
            if let Some(status) = child.try_wait().map_err(|_| Error::Shutdown)?
                && self.job.empty()
            {
                self.closed = true;
                return if force || status.success() {
                    Ok(())
                } else {
                    Err(Error::Process)
                };
            }
            if !force && self.cancelled.load(Ordering::Acquire) {
                return Err(Error::Cancelled);
            }
            if Instant::now() >= deadline {
                return Err(if force {
                    Error::Shutdown
                } else {
                    Error::Timeout
                });
            }
            std::thread::sleep(Duration::from_millis(5));
        }
    }
}
impl Drop for Exec<'_> {
    fn drop(&mut self) {
        self.cancel()
    }
}
impl ReadOnlyTransport for Exec<'_> {
    fn start(&mut self, brief: &Brief, deadline: Instant) -> Result<(), Error> {
        if self.child.is_some() || Instant::now() >= deadline {
            return Err(Error::Timeout);
        }
        let mut c = self
            .command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .creation_flags(0x08000000)
            .spawn()
            .map_err(|_| Error::Process)?;
        if !self.job.attach(&c) {
            let _ = c.kill();
            c.wait().map_err(|_| Error::Shutdown)?;
            return Err(Error::Blocked);
        }
        let output = c.stdout.take().ok_or(Error::Process)?;
        self.child = Some(c);
        let (send, rx) = mpsc::sync_channel(6);
        self.events = Some(rx);
        std::thread::spawn(move || {
            let mut reader = BufReader::new(output);
            let mut budget = MAX;
            loop {
                let mut row = Vec::new();
                match reader.by_ref().take(budget + 1).read_until(b'\n', &mut row) {
                    Ok(0) => break,
                    Ok(n) if n as u64 <= budget && row.ends_with(b"\n") => {
                        budget -= n as u64;
                        let ev = decode(&row);
                        let failed = ev.is_err();
                        if send.send(ev).is_err() || failed {
                            break;
                        }
                    }
                    _ => {
                        let _ = send.send(Err(Error::Schema));
                        break;
                    }
                }
            }
        });
        let mut stdin = self
            .child
            .as_mut()
            .and_then(|c| c.stdin.take())
            .ok_or(Error::Process)?;
        if self.cancelled.load(Ordering::Acquire) {
            return Err(Error::Cancelled);
        }
        writeln!(stdin,"No tools. Count lines starting at 1. Return only JSON with project '{}', source_hash '{}' and line number for blue in:\n{}",brief.project,brief.source_hash,INPUT).map_err(|_|Error::Process)
    }
    fn next(&mut self, deadline: Instant) -> Result<Option<Event>, Error> {
        loop {
            if self.cancelled.load(Ordering::Acquire) {
                return Err(Error::Cancelled);
            }
            if Instant::now() >= deadline {
                return Err(Error::Timeout);
            }
            match self
                .events
                .as_ref()
                .ok_or(Error::Process)?
                .recv_timeout(Duration::from_millis(10))
            {
                Ok(event) => return event.map(Some),
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => {
                    self.finish(false, deadline)?;
                    return Ok(None);
                }
            }
        }
    }
    fn cancel(&mut self) {
        let _ = self.finish(true, Instant::now() + Duration::from_secs(2));
    }
}
fn run(command: Command, flag: &AtomicBool, timeout: Duration) -> Result<u64, Error> {
    let hash = crate::digest(INPUT.as_bytes());
    let brief = Brief {
        project: PROJECT,
        source_hash: &hash,
        lines: 3,
    };
    let mut exec = Exec {
        command,
        child: None,
        job: Job::new()?,
        events: None,
        cancelled: flag,
        closed: false,
    };
    let result = verify_stream(&mut exec, &brief, timeout, || flag.load(Ordering::Acquire));
    if exec.child.is_some() && !exec.closed {
        return Err(Error::Shutdown);
    }
    match result {
        Ok(2) => Ok(2),
        Ok(_) => Err(Error::InvalidEvidence),
        e => e,
    }
}

// No caller-supplied "approved" flag. This release has no verified credit or tool boundary.
pub fn probe(binary: &Path, flag: &AtomicBool) -> Result<u64, Error> {
    let capability = crate::decision::REVIEW;
    if !capability.enabled
        || !capability.verified
        || capability.cost != Some(0)
        || !binary.is_absolute()
        || binary.file_name().is_none_or(|s| s != "codex.exe")
    {
        return Err(Error::Blocked);
    }
    if capability.version != JSONL_VERSION {
        return Err(Error::Blocked);
    }
    let tmp = tempfile::tempdir().map_err(|_| Error::Process)?;
    let mut c = Command::new(binary);
    c.current_dir(tmp.path()).env_clear();
    for k in [
        "SystemRoot",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "TEMP",
        "TMP",
    ] {
        if let Some(v) = std::env::var_os(k) {
            c.env(k, v);
        }
    }
    c.args([
        "exec",
        "--ephemeral",
        "--ignore-user-config",
        "--json",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
        "-",
    ]);
    run(c, flag, Duration::from_secs(60))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn jsonl_and_process_controls() {
        let temp = tempfile::tempdir().unwrap();
        let bin = temp.path().join("fixture.exe");
        assert!(
            Command::new("rustc")
                .args(["--edition", "2024", "tests/fixtures/jsonl_worker.rs", "-o"])
                .arg(&bin)
                .status()
                .unwrap()
                .success()
        );
        let flag = AtomicBool::new(false);
        let launch = |mode: &str, body: &str, ms| {
            let mut c = Command::new(&bin);
            c.current_dir(temp.path()).args([mode, body]);
            run(c, &flag, Duration::from_millis(ms))
        };
        let frame = |v: Value| format!("{v}\n");
        let mut stream = frame(json!({"type":"thread.started","thread_id":"tmp"}));
        stream += &frame(json!({"type":"turn.started"}));
        let message = |v: Value| {
            frame(
                json!({"type":"item.completed","item":{"type":"agent_message","text":v.to_string()}}),
            )
        };
        let end = frame(json!({"type":"turn.completed","usage":{}}));
        let correct = fixture()["expected"].clone();
        let good = format!("{stream}{}{end}", message(correct.clone()));
        assert_eq!(launch("emit", &good, 3000), Ok(2));
        let mut wrong = correct;
        wrong["line"] = json!(1);
        assert_eq!(
            launch("emit", &format!("{stream}{}{end}", message(wrong)), 3000),
            Err(Error::InvalidEvidence)
        );
        assert_eq!(launch("emit", &stream, 3000), Err(Error::Interrupted));
        assert_eq!(launch("emit", "{invalid}\n", 3000), Err(Error::Schema));
        assert_eq!(
            launch(
                "emit",
                &frame(json!({"type":"item.completed","item":{"type":"command_execution"}})),
                3000
            ),
            Err(Error::Schema)
        );
        assert_eq!(
            launch(
                "emit",
                &frame(json!({"type":"error","message":"usage limit reached"})),
                3000
            ),
            Err(Error::Quota)
        );
        assert_eq!(
            launch(
                "emit",
                &frame(json!({"type":"turn.failed","error":{"code":"invalid_session"}})),
                3000
            ),
            Err(Error::Session)
        );
        assert_eq!(launch("exit", "", 3000), Err(Error::Process));
        assert_eq!(launch("tree", "", 500), Err(Error::Timeout));
        assert_eq!(launch("hang", "", 180), Err(Error::Timeout));
        std::thread::scope(|scope| {
            scope.spawn(|| {
                std::thread::sleep(Duration::from_millis(150));
                flag.store(true, Ordering::Release);
            });
            assert_eq!(launch("hang", "", 3000), Err(Error::Cancelled));
        });
        assert_eq!(
            probe(&temp.path().join("codex.exe"), &AtomicBool::new(false)),
            Err(Error::Blocked)
        );
    }
}
