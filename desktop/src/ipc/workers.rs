use serde_json::{Value, json};
use std::{
    collections::{HashMap, VecDeque},
    sync::{Arc, Mutex, mpsc},
    thread,
    time::{Duration, Instant},
};

type Job = Box<dyn FnOnce() + Send + 'static>;

pub(super) struct WorkerPool {
    pub(super) sender: mpsc::SyncSender<Job>,
}

impl WorkerPool {
    pub(super) fn new(name: &str, workers: usize, capacity: usize) -> std::io::Result<Self> {
        let (sender, receiver) = mpsc::sync_channel::<Job>(capacity);
        let receiver = Arc::new(Mutex::new(receiver));
        for index in 0..workers {
            let receiver = receiver.clone();
            thread::Builder::new()
                .name(format!("{name}-{index}"))
                .spawn(move || {
                    loop {
                        // Release the receiver lock before executing the job.
                        let job = receiver.lock().ok().and_then(|rx| rx.recv().ok());
                        let Some(job) = job else { break };
                        if std::panic::catch_unwind(std::panic::AssertUnwindSafe(job)).is_err() {
                            eprintln!("IPC işçisi beklenmeyen bir hatayla karşılaştı.");
                        }
                    }
                })?;
        }
        Ok(Self { sender })
    }
}

pub(crate) struct WorkQueues {
    pub(super) normal: WorkerPool,
    pub(super) long: WorkerPool,
}

impl WorkQueues {
    pub(crate) fn new() -> std::io::Result<Self> {
        Ok(Self {
            normal: WorkerPool::new("studio-ipc", 4, 32)?,
            long: WorkerPool::new("studio-model", 2, 8)?,
        })
    }
}

pub(super) fn enqueue<F>(
    pool: &WorkerPool,
    emit: F,
    failure: Value,
    work: impl FnOnce(F) + Send + 'static,
) -> bool
where
    F: Fn(Value) + Send + Clone + 'static,
{
    let fallback = emit.clone();
    let mut panicked = failure.clone();
    panicked["code"] = json!("worker_panic");
    panicked["error"] = json!("İş beklenmeyen bir hatayla durdu. Yeniden dene.");
    panicked["message"] = panicked["error"].clone();
    let on_panic = emit.clone();
    if pool
        .sender
        .try_send(Box::new(move || {
            if std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| work(emit))).is_err() {
                on_panic(panicked);
            }
        }))
        .is_err()
    {
        fallback(failure);
        false
    } else {
        true
    }
}

pub(crate) fn busy_reply(cmd: &Value) -> Value {
    let kind = match cmd["cmd"].as_str().unwrap_or_default() {
        "send" => "done",
        "researchTask" => "researchTask",
        "deliver" => "delivery",
        "freeAI" => "freeAI",
        "board" => "board",
        "tool" => "tool",
        "models" | "start" => "models",
        "hardware" => "hardware",
        "remember" | "resume" => "recovery",
        _ => "error",
    };
    // Error replies must not echo arbitrary WebView payloads back to the UI.
    let text = |key: &str, max: usize| {
        cmd[key]
            .as_str()
            .filter(|s| s.len() <= max)
            .map(Value::from)
            .unwrap_or(Value::Null)
    };
    let number = |key: &str| {
        cmd[key]
            .as_u64()
            .filter(|n| *n <= 9_007_199_254_740_991)
            .map(Value::from)
            .unwrap_or(Value::Null)
    };
    let job = if cmd["job"].is_string() {
        text("job", 64)
    } else {
        number("job")
    };
    json!({"type":kind,"code":"busy","cmd":text("cmd",32),"ticket":number("ticket"),"error":"İş kuyruğu dolu. Biraz sonra yeniden dene.",
        "id":number("id"),"action":text("action",64),"job":job,"name":text("name",256),
        "ok":false,"message":"İş kuyruğu dolu. Biraz sonra yeniden dene."})
}

pub(crate) fn rate_limited_reply(cmd: &Value) -> Value {
    let mut reply = busy_reply(cmd);
    reply["code"] = json!("rate_limited");
    reply["error"] = json!("Çok sık istek gönderildi. Biraz sonra yeniden dene.");
    reply["message"] = reply["error"].clone();
    reply
}

#[derive(Default)]
pub(crate) struct RateLimiter {
    windows: HashMap<&'static str, VecDeque<Instant>>,
}

impl RateLimiter {
    // Only names returned by the IPC router enter this map.
    pub(super) fn allow_at(&mut self, route: &'static str, now: Instant) -> bool {
        let limit = match route {
            "send" | "freeAI" => 6,
            "deliver" => 12,
            // A single research workflow can rapidly load, pause and resume.
            "researchTask" => 60,
            _ => 60,
        };
        let window = self.windows.entry(route).or_default();
        while window
            .front()
            .is_some_and(|t| now.duration_since(*t) >= Duration::from_secs(1))
        {
            window.pop_front();
        }
        if window.len() >= limit {
            return false;
        }
        window.push_back(now);
        true
    }
}

#[derive(Default)]
pub(crate) struct ProgressMailbox(Mutex<HashMap<u64, Value>>);

impl ProgressMailbox {
    pub(crate) fn publish(&self, id: u64, value: Value, wake: impl FnOnce(u64)) {
        let mut pending = self.0.lock().unwrap_or_else(|error| error.into_inner());
        let first = pending.insert(id, value).is_none();
        drop(pending);
        if first {
            wake(id);
        }
    }

    pub(crate) fn take(&self, id: u64) -> Option<Value> {
        self.0
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .remove(&id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};

    #[test]
    fn burst_is_limited_with_correlated_replies_and_recovers() {
        let mut limiter = RateLimiter::default();
        let now = Instant::now();
        for id in 0..1000 {
            if !limiter.allow_at("send", now) {
                let reply = rate_limited_reply(&json!({"cmd":"send", "id":id}));
                assert_eq!(reply["id"], id);
                assert_eq!(reply["type"], "done");
                assert_eq!(reply["code"], "rate_limited");
                assert!(id >= 6);
            } else {
                assert!(id < 6);
            }
        }
        assert!(limiter.allow_at("theme", now));
        assert!(limiter.allow_at("send", now + Duration::from_secs(1)));
    }

    #[test]
    fn progress_keeps_latest_value_and_wakes_once_per_pending_id() {
        let mailbox = ProgressMailbox::default();
        let wakes = AtomicUsize::new(0);
        for n in 0..1000 {
            mailbox.publish(7, json!({"n":n}), |_| {
                wakes.fetch_add(1, Ordering::Relaxed);
            });
        }
        mailbox.publish(8, json!({"n":1}), |_| {
            wakes.fetch_add(1, Ordering::Relaxed);
        });
        assert_eq!(wakes.load(Ordering::Relaxed), 2);
        assert_eq!(mailbox.take(7), Some(json!({"n":999})));
        assert_eq!(mailbox.take(8), Some(json!({"n":1})));
        mailbox.publish(7, json!({"n":1000}), |_| {
            wakes.fetch_add(1, Ordering::Relaxed);
        });
        assert_eq!(wakes.load(Ordering::Relaxed), 3);
    }

    #[test]
    fn rejection_does_not_echo_unbounded_or_structured_input() {
        let reply = busy_reply(&json!({"cmd":"send","id":{"payload":"private"},
            "ticket":1,"action":"x".repeat(1000),"job":"a".repeat(32)}));
        assert!(reply["id"].is_null());
        assert!(reply["action"].is_null());
        assert_eq!(reply["ticket"], 1);
        assert_eq!(reply["job"], "a".repeat(32));
    }
}
