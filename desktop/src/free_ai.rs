//! Only one HTTPS destination, no redirects, no retries or paid models.
use eminhub_desktop::Result;
use serde_json::{Value, json};
use std::{
    ffi::c_void,
    ptr::{null, null_mut},
};
use windows_sys::{Win32::Networking::WinHttp::*, core::w};

const DOWN: &str = "Bağlantı kurulamadı veya zaman aşımı oldu. Elle aktarabilirsin.";
const BAD: &str = "Kullanılabilir bir yanıt alınamadı. Elle aktarabilirsin.";
fn prepare(cmd: &Value) -> Result<(&str, Value)> {
    if cmd["approved"] != true {
        return Err("Gönderim onayı gerekli.");
    }
    let key = cmd["key"]
        .as_str()
        .filter(|k| {
            k.starts_with("sk-or-")
                && (20..=256).contains(&k.len())
                && k.bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
        })
        .ok_or("OpenRouter anahtarını kontrol et.")?;
    let text = cmd["text"]
        .as_str()
        .filter(|s| {
            !s.trim().is_empty()
                && s.encode_utf16().count() <= 12000
                && !s.contains("sk-or-")
                && !s
                    .chars()
                    .any(|c| c.is_control() && !matches!(c, '\n' | '\r' | '\t'))
        })
        .ok_or("Metin boş, çok uzun veya anahtar içeriyor.")?;
    Ok((
        key,
        json!({"model":"openrouter/free","messages":[{"role":"user","content":text}],"max_tokens":1400,"stream":false}),
    ))
}
fn answer(status: u32, raw: &[u8]) -> Result<String> {
    match status {
        200 => {}
        401 | 403 => return Err("Anahtar veya sağlayıcı izinleri geçersiz."),
        402 => return Err("Ücretli kullanım engellendi. Elle aktar."),
        429 => return Err("Ücretsiz kota sınırı. Daha sonra dene veya elle aktar."),
        _ => return Err(BAD),
    }
    let v: Value = serde_json::from_slice(raw).map_err(|_| BAD)?;
    let text = v["choices"][0]["message"]["content"]
        .as_str()
        .filter(|s| !s.trim().is_empty() && s.encode_utf16().count() <= 16000)
        .ok_or(BAD)?;
    Ok(text.to_owned())
}
struct Handle(*mut c_void);
impl Handle {
    fn new(p: *mut c_void) -> Result<Self> {
        if p.is_null() { Err(DOWN) } else { Ok(Self(p)) }
    }
}
impl Drop for Handle {
    fn drop(&mut self) {
        // Only non-null, owned WinHTTP handles reach Drop.
        unsafe {
            WinHttpCloseHandle(self.0);
        }
    }
}
pub fn send(cmd: &Value) -> Result<String> {
    let (key, body) = prepare(cmd)?;
    let count = body["messages"][0]["content"]
        .as_str()
        .ok_or(BAD)?
        .encode_utf16()
        .count();
    let text = body["messages"][0]["content"].as_str().ok_or(BAD)?;
    let chars: Vec<char> = text.chars().collect();
    let pages = chars.len().div_ceil(600);
    for (index, page) in chars.chunks(600).enumerate() {
        let preview: String = page.iter().collect();
        let answer = rfd::MessageDialog::new()
            .set_title(format!("Gönderilecek metin · {}/{}", index + 1, pages))
            .set_description(format!("OpenRouter önizlemesi\n\n{preview}"))
            .set_buttons(rfd::MessageButtons::OkCancel)
            .show();
        if answer != rfd::MessageDialogResult::Ok {
            return Err("Gönderim iptal edildi.");
        }
    }
    let approval = rfd::MessageDialog::new()
        .set_title("EminHub · Tek seferlik dış gönderim")
        .set_description(format!("İncelediğin {count} UTF-16 birimi OpenRouter ve seçtiği modele iletilecek. Sağlayıcı verileri saklayabilir. Gönderilsin mi?"))
        .set_buttons(rfd::MessageButtons::YesNo)
        .show();
    if approval != rfd::MessageDialogResult::Yes {
        return Err("Gönderim iptal edildi.");
    }
    let payload = body.to_string();
    let len = payload.len() as u32;
    let headers: Vec<u16> =
        format!("Authorization: Bearer {key}\r\nContent-Type: application/json\r\n")
            .encode_utf16()
            .collect();
    // Synchronous handles drop request-first. Header and payload buffers live
    // through receive. All byte counts match their destination buffers.
    unsafe {
        let session = Handle::new(WinHttpOpen(
            w!("EminHub"),
            WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
            null(),
            null(),
            0,
        ))?;
        if WinHttpSetTimeouts(session.0, 5000, 10000, 15000, 60000) == 0 {
            return Err(DOWN);
        }
        let server = Handle::new(WinHttpConnect(session.0, w!("openrouter.ai"), 443, 0))?;
        let req = Handle::new(WinHttpOpenRequest(
            server.0,
            w!("POST"),
            w!("/api/v1/chat/completions"),
            null(),
            null(),
            null(),
            WINHTTP_FLAG_SECURE,
        ))?;
        let policy = WINHTTP_OPTION_REDIRECT_POLICY_NEVER;
        if WinHttpSetOption(
            req.0,
            WINHTTP_OPTION_REDIRECT_POLICY,
            (&raw const policy).cast(),
            4,
        ) == 0
            || WinHttpSendRequest(
                req.0,
                headers.as_ptr(),
                headers.len() as u32,
                payload.as_ptr().cast(),
                len,
                len,
                0,
            ) == 0
            || WinHttpReceiveResponse(req.0, null_mut()) == 0
        {
            return Err(DOWN);
        }
        let mut status = 0u32;
        let mut size = 4u32;
        if WinHttpQueryHeaders(
            req.0,
            WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
            null(),
            (&raw mut status).cast(),
            &mut size,
            null_mut(),
        ) == 0
        {
            return Err(DOWN);
        }
        if status != 200 {
            return answer(status, &[]);
        }
        let mut buf = [0u8; 8192];
        let mut data = Vec::new();
        loop {
            let mut count = 0;
            if WinHttpReadData(req.0, buf.as_mut_ptr().cast(), buf.len() as u32, &mut count) == 0 {
                return Err(DOWN);
            }
            if count == 0 {
                break;
            }
            if data.len() + count as usize > 262144 {
                return Err(BAD);
            }
            data.extend_from_slice(&buf[..count as usize])
        }
        answer(status, &data)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn one_approved_free_request_only() {
        let mut cmd = json!({"key":"sk-or-test-only-123456789","text":"İlk iş","notes":"GİZLİ","model":"paid"});
        assert!(prepare(&cmd).is_err());
        cmd["approved"] = json!(true);
        let (_, body) = prepare(&cmd).unwrap();
        assert_eq!(body["model"], "openrouter/free");
        assert_eq!(body["messages"][0]["content"], "İlk iş");
        assert!(!body.to_string().contains("GİZLİ"));
        assert!(!body.to_string().contains("sk-or-"));
        cmd["key"] = json!("sk-or-test-only-123456789\r\nother");
        assert!(prepare(&cmd).is_err());
    }
    #[test]
    fn response_never_exposes_raw_error() {
        for code in [301, 401, 402, 403, 429, 500, 503] {
            assert!(!answer(code, b"private").unwrap_err().contains("private"))
        }
        assert!(answer(200, b"{}").is_err());
        assert_eq!(
            answer(200, br#"{"choices":[{"message":{"content":"OK"}}]}"#).unwrap(),
            "OK"
        );
    }
}
