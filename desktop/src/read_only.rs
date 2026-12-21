//! The CLI transport is restricted to a fixed synthetic probe. No Studio launch endpoint.
pub mod codex;
use std::time::{Duration, Instant};
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub enum Error {
    Cancelled,
    Timeout,
    Quota,
    Session,
    Schema,
    InvalidEvidence,
    Interrupted,
    Blocked,
    Process,
    Shutdown,
}
pub struct Brief<'a> {
    pub project: &'a str,
    pub source_hash: &'a str,
    pub lines: u64,
}
#[derive(Debug, Clone)]
pub enum Event {
    ThreadStarted,
    TurnStarted,
    Evidence {
        project: String,
        source_hash: String,
        line: u64,
    },
    TurnCompleted,
    Failed(Error),
    Unknown,
}
pub trait ReadOnlyTransport {
    fn start(&mut self, brief: &Brief, deadline: Instant) -> Result<(), Error>;
    // Must return within the requested interval. None means the stream ended.
    fn next(&mut self, deadline: Instant) -> Result<Option<Event>, Error>;
    fn cancel(&mut self);
}
pub fn verify_stream(
    transport: &mut impl ReadOnlyTransport,
    brief: &Brief,
    timeout: Duration,
    cancelled: impl Fn() -> bool,
) -> Result<u64, Error> {
    if brief.project.is_empty()
        || brief.lines == 0
        || brief.source_hash.len() != 64
        || !brief.source_hash.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return Err(Error::InvalidEvidence);
    }
    let deadline = Instant::now().checked_add(timeout).ok_or(Error::Timeout)?;
    let check = || {
        if cancelled() {
            Err(Error::Cancelled)
        } else if Instant::now() >= deadline {
            Err(Error::Timeout)
        } else {
            Ok(())
        }
    };
    check()?;
    let result = (|| {
        transport.start(brief, deadline)?;
        let mut stage = 0;
        let mut answer = 0;
        loop {
            check()?;
            let event = transport.next(deadline)?;
            check()?;
            match (stage, event) {
                (0, Some(Event::ThreadStarted)) => stage = 1,
                (1, Some(Event::TurnStarted)) => stage = 2,
                (
                    2,
                    Some(Event::Evidence {
                        project,
                        source_hash,
                        line,
                    }),
                ) => {
                    if project != brief.project
                        || source_hash != brief.source_hash
                        || line == 0
                        || line > brief.lines
                    {
                        return Err(Error::InvalidEvidence);
                    }
                    answer = line;
                    stage = 3;
                }
                (3, Some(Event::TurnCompleted)) => stage = 4,
                (4, None) => return Ok(answer),
                (_, None) => return Err(Error::Interrupted),
                (_, Some(Event::Failed(reason))) => return Err(reason),
                _ => return Err(Error::Schema),
            }
        }
    })();
    if result.is_err() {
        transport.cancel()
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    use Event::*;
    struct Fake {
        events: std::vec::IntoIter<Event>,
        started: bool,
        stopped: bool,
    }
    impl Fake {
        fn new(events: Vec<Event>) -> Self {
            Self {
                events: events.into_iter(),
                started: false,
                stopped: false,
            }
        }
    }
    impl ReadOnlyTransport for Fake {
        fn start(&mut self, _: &Brief, _: Instant) -> Result<(), Error> {
            self.started = true;
            Ok(())
        }
        fn next(&mut self, _: Instant) -> Result<Option<Event>, Error> {
            Ok(self.events.next())
        }
        fn cancel(&mut self) {
            self.stopped = true
        }
    }
    #[test]
    fn fake_only() {
        let hash = "a".repeat(64);
        let b = Brief {
            project: "A",
            source_hash: &hash,
            lines: 2,
        };
        let ev = |p: &str, line| Evidence {
            project: p.into(),
            source_hash: hash.clone(),
            line,
        };
        let t = Duration::from_secs(5);
        let mut good = Fake::new(vec![ThreadStarted, TurnStarted, ev("A", 2), TurnCompleted]);
        assert_eq!(verify_stream(&mut good, &b, t, || false), Ok(2));
        assert!(good.started && !good.stopped);
        for (events, error) in [
            (vec![Failed(Error::Quota)], Error::Quota),
            (vec![Failed(Error::Session)], Error::Session),
            (vec![Unknown], Error::Schema),
            (vec![TurnCompleted], Error::Schema),
            (vec![ThreadStarted], Error::Interrupted),
            (vec![Failed(Error::Timeout)], Error::Timeout),
            (
                vec![ThreadStarted, TurnStarted, ev("A", 3)],
                Error::InvalidEvidence,
            ),
            (
                vec![ThreadStarted, TurnStarted, ev("B", 1)],
                Error::InvalidEvidence,
            ),
        ] {
            let mut fake = Fake::new(events);
            assert_eq!(verify_stream(&mut fake, &b, t, || false), Err(error));
            assert!(fake.stopped);
        }
        let mut fake = Fake::new(vec![]);
        assert_eq!(
            verify_stream(&mut fake, &b, Duration::ZERO, || false),
            Err(Error::Timeout)
        );
        assert!(!fake.started);
        let calls = std::cell::Cell::new(0);
        assert_eq!(
            verify_stream(&mut fake, &b, t, || {
                calls.set(calls.get() + 1);
                calls.get() > 1
            }),
            Err(Error::Cancelled)
        );
        assert!(fake.started && fake.stopped);
    }
}
