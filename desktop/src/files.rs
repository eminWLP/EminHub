use crate::model;
use rfd::FileDialog;
use serde_json::{Value, json};
use std::{fs::File, io::Read};

const LIMIT: u64 = 4 * 1024 * 1024;
const ERROR: &str = "Geçerli bir EminHub sohbeti seç (JSON, en fazla 4 MB).";
pub(crate) fn validate(v: &Value) -> Result<(), &'static str> {
    if v["version"].as_u64() != Some(1)
        || !model::valid(&v["messages"])
        || !v["model"]
            .as_str()
            .is_some_and(|s| !s.trim().is_empty() && s.len() <= 256)
    {
        return Err(ERROR);
    }
    Ok(())
}
pub fn handle(cmd: &Value) -> Result<Value, &'static str> {
    let kind = cmd["cmd"].as_str().ok_or(ERROR)?;
    let dialog = FileDialog::new();
    if kind == "saveCode" {
        let text = cmd["text"].as_str().filter(|s| {
            !s.trim().is_empty() && s.len() <= 65536 && !s.contains('\0')
        }).ok_or("Kod boş veya 64 KB sınırını aşıyor.")?;
        let extensions = ["txt", "py", "js", "ts", "rs", "css", "html", "md", "json"];
        let Some(path) = dialog.set_title("Kodu yeni dosyaya kaydet · Otomatik çalıştırılmaz")
            .add_filter("Kaynak dosyası", &extensions).set_file_name("kod.txt").save_file()
        else {
            return Ok(Value::Null);
        };
        if !path.extension().and_then(|e| e.to_str()).is_some_and(|e| extensions.contains(&e)) {
            return Err("Desteklenen bir kaynak dosyası uzantısı seç.");
        }
        eminhub_desktop::checkpoint::save_new(&path, text.as_bytes())?;
        return Ok(json!({"type":"codeSaved"}));
    }
    if kind == "open" || kind == "attach" {
        let attach = kind == "attach";
        let filter = if attach {
            dialog.add_filter("Metin", &["txt", "md", "rs", "py", "csv"])
        } else {
            dialog.add_filter("EminHub", &["json"])
        };
        let Some(path) = filter.pick_file() else {
            return Ok(json!(null));
        };
        let max = if attach { 32768 } else { LIMIT };
        if !path.is_file() {
            return Err("Dosya bulunamadı.");
        }
        let mut s = String::new();
        File::open(&path)
            .and_then(|f| f.take(max + 1).read_to_string(&mut s))
            .map_err(|_| "UTF-8 metin dosyası okunamadı.")?;
        if s.len() as u64 > max || s.contains('\0') {
            return Err(
                "Dosya boyutunu ve biçimini kontrol et. Ek sınırı 32 KB, sohbet sınırı 4 MB.",
            );
        }
        if attach {
            return Ok(
                json!({"type":"attachment","name":path.file_name().unwrap_or_default().to_string_lossy(),"text":s}),
            );
        }
        let data: Value = serde_json::from_str(&s).map_err(|_| ERROR)?;
        validate(&data)?;
        return Ok(json!({"type":"session","data":data}));
    }
    let data = &cmd["session"];
    validate(data)?;
    let (ext, content) = if kind == "save" {
        (
            "json",
            serde_json::to_string_pretty(data).map_err(|_| ERROR)?,
        )
    } else {
        let mut s = String::from("# EminHub\n");
        for m in data["messages"].as_array().unwrap() {
            let name = if m["role"] == "user" {
                "Sen"
            } else {
                "EminHub"
            };
            s.push_str(&format!(
                "\n## {name}\n\n{}\n",
                m["content"].as_str().unwrap()
            ));
        }
        ("md", s)
    };
    if content.len() as u64 > LIMIT {
        return Err("Sohbet 4 MB sınırını aşıyor.");
    }
    let Some(path) = dialog
        .add_filter("Sohbet", &[ext])
        .set_file_name(format!("EminHub.{ext}"))
        .save_file()
    else {
        return Ok(json!(null));
    };
    if path.extension().and_then(|x| x.to_str()) != Some(ext) {
        return Err("Dosya uzantısı geçersiz.");
    }
    eminhub_desktop::checkpoint::save_new(&path, content.as_bytes())?;
    Ok(json!({"type":"saved"}))
}

#[test]
fn classic_format() {
    let mut data =
        json!({"version":1,"model":"qwen3:8b","messages":[{"role":"user","content":"Merhaba"}]});
    assert!(validate(&data).is_ok());
    data["version"] = json!(true);
    assert!(validate(&data).is_err());
}
