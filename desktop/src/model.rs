use serde_json::{Value, json};
use std::io::{BufRead, BufReader, Read};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

pub fn local_address() -> crate::Result<String> {
    let port = match std::env::var("EMINHUB_OLLAMA_PORT") {
        Ok(s) => s
            .parse::<u16>()
            .ok()
            .filter(|p| *p >= 1024)
            .ok_or("Geçersiz yerel bağlantı noktası.")?,
        Err(std::env::VarError::NotPresent) => 11434,
        Err(_) => return Err("Bağlantı noktası okunamadı."),
    };
    Ok(format!("127.0.0.1:{port}"))
}
fn endpoint(path: &str) -> crate::Result<String> {
    Ok(format!("http://{}/api/{path}", local_address()?))
}
const DOWN: &str = "Ollama bağlantısı kurulamadı. Ollama’yı açıp modelleri yenile.";
const BAD: &str = "Model geçerli bir yanıt göndermedi.";

pub(crate) fn agent(seconds: u64) -> ureq::Agent {
    ureq::Agent::config_builder()
        .proxy(None)
        .max_redirects(0)
        .timeout_global(Some(Duration::from_secs(seconds)))
        .build()
        .into()
}

fn local(data: &Value) -> Result<Vec<String>, &'static str> {
    let mut names = Vec::new();
    for m in data["models"].as_array().ok_or(BAD)? {
        if let Some(name) = m["name"].as_str()
            && !name.trim().is_empty()
            && name.len() <= 256
            && !name.to_ascii_lowercase().ends_with("cloud")
            && m["remote_model"].is_null()
            && m["remote_host"].is_null()
        {
            names.push(name.to_owned())
        }
    }
    Ok(names)
}

pub fn models() -> Result<Vec<String>, &'static str> {
    local(&tags()?)
}
fn slot(
    name: &str,
    kind: &str,
    stop: &AtomicBool,
    progress: impl FnMut(Option<u128>),
) -> crate::Result<crate::gpu::Slot> {
    let tags = tags()?;
    let size = tags["models"]
        .as_array()
        .and_then(|items| items.iter().find(|m| m["name"] == name))
        .and_then(|m| m["size"].as_u64());
    let resident = || {
        fetch("ps").ok().is_some_and(|ps| {
            ps["models"].as_array().is_some_and(|items| {
                items
                    .iter()
                    .any(|m| m["name"] == name && m["size_vram"].as_u64().is_some_and(|v| v > 0))
            })
        })
    };
    crate::gpu::Slot::enter_with_progress(kind, size, resident, stop, progress)
}
fn tags() -> crate::Result<Value> {
    fetch("tags")
}
fn fetch(route: &str) -> crate::Result<Value> {
    let mut res = agent(6).get(endpoint(route)?).call().map_err(|_| DOWN)?;
    if !res.status().is_success() {
        return Err(DOWN);
    }
    let data = res
        .body_mut()
        .with_config()
        .limit(4_194_304)
        .read_to_vec()
        .map_err(|_| BAD)?;
    serde_json::from_slice(&data).map_err(|_| BAD)
}
pub fn fingerprint(name: &str) -> crate::Result<String> {
    let data = tags()?;
    if !local(&data)?.iter().any(|s| s == name) {
        return Err("Model yerelde bulunamadı.");
    }
    let row = data["models"]
        .as_array()
        .ok_or(BAD)?
        .iter()
        .find(|m| m["name"] == name)
        .ok_or(BAD)?;
    let raw = row["digest"].as_str().ok_or(BAD)?;
    let hash = raw.strip_prefix("sha256:").unwrap_or(raw);
    if hash.len() != 64 || !hash.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err(BAD);
    }
    Ok(hash.to_ascii_lowercase())
}
pub fn embed(name: &str, input: &[&str], expected: &str) -> crate::Result<Vec<Vec<f64>>> {
    if input.is_empty()
        || input.len() > 8
        || input.iter().any(|s| s.chars().count() > 4000)
        || fingerprint(name)? != expected
    {
        return Err(BAD);
    }
    let mut job = slot(name, "embed", &false.into(), |_| {})?;
    let mut body = json!({"model":name,"input":input});
    if job.cpu {
        body["options"] = json!({"num_gpu":0})
    }
    let mut response = agent(180)
        .post(endpoint("embed")?)
        .header("Content-Type", "application/json")
        .send(body.to_string())
        .map_err(|_| "Yerel gömme modeli yanıt vermedi.")?;
    if !response.status().is_success() {
        return Err(BAD);
    }
    let data = response
        .body_mut()
        .with_config()
        .limit(8388608)
        .read_to_vec()
        .map_err(|_| BAD)?;
    let mut reply: Value = serde_json::from_slice(&data).map_err(|_| BAD)?;
    let vectors: Vec<Vec<f64>> =
        serde_json::from_value(reply["embeddings"].take()).map_err(|_| BAD)?;
    if vectors.len() != input.len()
        || vectors
            .iter()
            .any(|v| v.is_empty() || v.len() > 4096 || v.len() != vectors[0].len())
        || fingerprint(name)? != expected
    {
        return Err(BAD);
    }
    job.finish(true, false)?;
    Ok(vectors)
}

pub fn valid(messages: &Value) -> bool {
    messages.as_array().is_some_and(|rows| {
        rows.len() <= 10000
            && rows.iter().all(|row| {
                row.as_object().is_some_and(|obj| obj.len() == 2)
                    && matches!(row["role"].as_str(), Some("user" | "assistant"))
                    && row["content"].is_string()
            })
    })
}

fn stream(
    mut input: impl BufRead,
    stop: &AtomicBool,
    mut emit: impl FnMut(&str),
) -> Result<(), &'static str> {
    let mut line = Vec::new();
    let mut total = 0;
    let mut visible = false;
    loop {
        if stop.load(Ordering::Relaxed) {
            return Ok(());
        }
        line.clear();
        let n = (&mut input)
            .take(1_048_577)
            .read_until(b'\n', &mut line)
            .map_err(|_| BAD)?;
        total += n;
        if n == 0 || n > 1_048_576 || total > 8_388_608 {
            return Err(BAD);
        }
        let row: Value = serde_json::from_slice(&line).map_err(|_| BAD)?;
        if row.get("error").is_some() {
            return Err(BAD);
        }
        let chunk = row["message"]["content"].as_str().ok_or(BAD)?;
        if !chunk.is_empty() {
            visible |= !chunk.trim().is_empty();
            emit(chunk);
        }
        if row["done"] == true {
            return if visible { Ok(()) } else { Err(BAD) };
        }
    }
}

pub fn ask(request: &Value, stop: &AtomicBool, emit: impl FnMut(&str)) -> Result<(), &'static str> {
    ask_with_progress(request, stop, emit, |_| {})
}
pub fn ask_with_progress(
    request: &Value,
    stop: &AtomicBool,
    emit: impl FnMut(&str),
    progress: impl FnMut(Option<u128>),
) -> crate::Result<()> {
    let name = request["model"].as_str().ok_or(BAD)?;
    let messages = &request["messages"];
    if !valid(messages)
        || messages
            .as_array()
            .is_none_or(|a| a.is_empty() || a.len() > 32)
        || messages.to_string().len() > 262144
    {
        return Err("Bağlam çok uzun. Yeni bir sohbet aç.");
    }
    if !models()?.iter().any(|m| m == name) {
        return Err("Seçili model yerelde bulunamadı.");
    }
    if stop.load(Ordering::Relaxed) {
        return Ok(());
    }
    let mut body = json!({"model":name,"messages":messages,"stream":true});
    if request["fast"] == true {
        body["think"] = json!(false)
    }
    let mut job = slot(name, "chat", stop, progress)?;
    if job.cpu {
        body["options"] = json!({"num_gpu":0})
    }
    if stop.load(Ordering::Relaxed) {
        return job.finish(false, true);
    }
    let res = agent(240)
        .post(endpoint("chat")?)
        .header("Content-Type", "application/json")
        .send(body.to_string())
        .map_err(|_| "Yanıt alınamadı. Modeli kontrol et veya hızlı modu kapat.")?;
    if !res.status().is_success() {
        return Err(BAD);
    }
    // A cancelled UI stops displaying tokens immediately. Hold the slot until
    // Ollama actually finishes its response or the transport times out.
    let mut emit = emit;
    let result = stream(
        BufReader::new(res.into_body().into_reader()),
        &false.into(),
        |chunk| {
            if !stop.load(Ordering::Relaxed) {
                emit(chunk)
            }
        },
    );
    job.finish(result.is_ok(), stop.load(Ordering::Relaxed))?;
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exclude_remote() {
        assert_eq!(local(&json!({"models":[{"name":"test"},{"name":"x:CLOUD"},{"name":"remote","remote_host":"host"},{"name":"r","remote_model":"other"}]})).unwrap(), ["test"]);
    }
    #[test]
    fn check_roles() {
        assert!(valid(&json!([{"role":"user","content":"Türkçe"}])));
        assert!(!valid(&json!([{"role":"system","content":"no"}])));
        assert!(!valid(&json!([{"role":"user","content":"ok","tool":"no"}])));
    }
    #[test]
    fn check_stream() {
        let row = "{\"message\":{\"content\":\"ş\"},\"done\":true}\n";
        let mut out = String::new();
        let stop = AtomicBool::new(false);
        stream(row.as_bytes(), &stop, |s| out.push_str(s)).unwrap();
        assert_eq!(out, "ş");
        assert!(stream(row.replace("true", "false").as_bytes(), &stop, |_| {}).is_err());
        stop.store(true, Ordering::Relaxed);
        stream(row.as_bytes(), &stop, |_| panic!()).unwrap();
    }
}
#[cfg(test)]
#[test]
fn durability() {
    use crate::{notes::Notes, vault, workspace::Workspace};
    use std::{fs, io::Write, time::Instant};
    let duration = std::env::var("EMINHUB_TEST_SECONDS")
        .ok()
        .and_then(|x| x.parse::<u64>().ok())
        .unwrap_or(0)
        .min(7200);
    let start = Instant::now();
    let mut n = 0;
    loop {
        let tick = Instant::now();
        let stop = AtomicBool::new(false);
        let mut answer = String::new();
        let stream_data = concat!(
            r#"{"message":{"content":"Merhaba"},"done":false}"#,
            "\n",
            r#"{"message":{"content":" dünya"},"done":true}"#,
            "\n"
        );
        let cancel = n % 2 == 0;
        stream(stream_data.as_bytes(), &stop, |chunk| {
            answer.push_str(chunk);
            if cancel {
                stop.store(true, Ordering::Relaxed)
            }
        })
        .unwrap();
        assert_eq!(answer, if cancel { "Merhaba" } else { "Merhaba dünya" });
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().join("kasa");
        let db = tmp.path().join("notes.sqlite3");
        Notes::open(&db).unwrap().add(&answer).unwrap();
        assert_eq!(
            Notes::read_only(&db)
                .unwrap()
                .find("merhaba", true)
                .unwrap()
                .len(),
            1
        );
        vault::capture(
            &root,
            &json!({"kind":"session","body":answer,"title":"Oturum","source":"","next":""}),
        )
        .unwrap();
        let path = tmp.path().join("copy.json");
        vault::backup(&root, &path).unwrap();
        let dest = tmp.path().join("restored");
        vault::restore(&path, &dest).unwrap();
        let ws = Workspace::new(&dest).unwrap();
        assert!(!ws.search("merhaba", 10, true).unwrap().is_empty());
        // Exercise task exchange and chat assembly in the same temporary
        // workspace as the restored vault. No user files or network are used.
        std::fs::write(dest.join("plan.md"), "Işık planı").unwrap();
        let task = tmp.path().join("handoff.json");
        crate::handoff::save_task(
            &ws,
            &json!({"goal":"Planı incele","kind":"review","paths":["plan.md"]}),
            &task,
        )
        .unwrap();
        assert_eq!(
            crate::handoff::review_task(&ws, &task).unwrap()["requires_review"],
            false
        );
        std::fs::write(dest.join("plan.md"), "Yeni ışık planı").unwrap();
        assert_eq!(
            crate::handoff::review_task(&ws, &task).unwrap()["sources"][0]["state"],
            "changed"
        );
        let prompt = crate::chat::prompt(&json!({
            "draft":"Devam et","history":[
                {"role":"user","content":"Merhaba"},
                {"role":"assistant","content":answer}
            ]
        }))
        .unwrap();
        assert_eq!(prompt["messages"].as_array().unwrap().len(), 3);
        tmp.close().unwrap();
        n += 1;
        if duration > 0 {
            let mut log = fs::OpenOptions::new()
                .create(true)
                .append(true)
                .open("studio-soak.jsonl")
                .unwrap();
            writeln!(log,"{}",json!({"cycle":n,"elapsed_s":start.elapsed().as_secs(),"ms":tick.elapsed().as_millis(),"cancel":cancel})).unwrap();
            log.sync_data().unwrap()
        }
        if start.elapsed().as_secs() >= duration {
            break;
        }
        std::thread::sleep(Duration::from_secs(5))
    }
}
