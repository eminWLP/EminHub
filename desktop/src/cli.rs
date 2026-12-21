use eminhub_desktop::checkpoint;
use eminhub_desktop::{Result, handoff, mcp, model, notes::Notes, workspace::Workspace};
use serde_json::{Value, json};
use std::io::{Read, Write};
use std::path::Path;
fn run(a: &[String]) -> Result<()> {
    let arg = |i: usize| {
        a.get(i)
            .map(String::as_str)
            .ok_or("Eksik seçenek. Yardım için --help")
    };
    let root = || Workspace::new(Path::new(arg(1)?));
    let cmd = a.first().map(String::as_str).unwrap_or("--help");
    let value = match cmd {
        "word-count" if a.len() == 2 => {
            let mut bytes = Vec::new();
            std::io::stdin()
                .take(65537)
                .read_to_end(&mut bytes)
                .map_err(|_| "stdin")?;
            eminhub_desktop::local::count(arg(1)?, &bytes)?
        }
        "capabilities" => eminhub_desktop::decision::catalog(),
        "--version" => {
            println!("{}", env!("CARGO_PKG_VERSION"));
            return Ok(());
        }
        "--help" | "help" => {
            println!(" code-map KLASOR [SEMBOL]");
            println!(
                "EminHub Rust
 --version
 status
 capabilities
 word-count v1|v2 (stdin JSON)
 gpu
 metrics DOSYA
 measure ESKİ_DOSYA_VEYA_- YENİ_DOSYA --approve (JSON)
 profile-check DOSYA
 profile-create DOSYA MODEL --approve
 assets KLASÖR [FFPROBE_EXE_TAM_YOLU]
 chat MODEL MESAJ [--fast]
 route AYAR_JSON MESAJ
 auto AYAR_JSON MESAJ [--fast]
 files KLASÖR
 read KLASÖR DOSYA
 search KLASÖR SORGU
 ranked KLASÖR SORGU
 search-status KLASÖR SORGU
 ranked-status KLASÖR SORGU
 index KLASÖR YENİ_DİZİN MODEL --approve
 semantic KLASÖR DİZİN MODEL SORGU
 hybrid KLASÖR DİZİN MODEL SORGU
 mcp KLASÖR
 vault KLASÖR [SORGU] [all|note|task|open|done|decision|session|inbox]
 capture KLASÖR --approve (standart girdiden JSON)
 checkpoint KLASÖR YEDEK DOSYA [DOSYA...] --approve
 checkpoint-review KLASÖR YEDEK
 notes VERİTABANI [SORGU]
 note-add VERİTABANI METİN --approve
 notes-backup VERİTABANI
 notes-restore YEDEK YENİ_VERİTABANI --approve
 handoff   (standart girdiden JSON)
 handoff-save KLASÖR YENİ_JSON --approve (standart girdiden JSON)
 handoff-review KLASÖR JSON
 "
            );
            return Ok(());
        }
        "gpu" => eminhub_desktop::gpu::monitor()?,
        "status" => json!(model::models()?),
        "vault" => eminhub_desktop::vault::browse(
            Path::new(arg(1)?),
            a.get(2).map(String::as_str).unwrap_or(""),
            a.get(3).map(String::as_str).unwrap_or("all"),
        )?,
        "capture" if arg(2)? == "--approve" => {
            let mut bytes = vec![];
            std::io::stdin()
                .take(131073)
                .read_to_end(&mut bytes)
                .map_err(|_| "Girdi okunamadı.")?;
            if bytes.len() > 131072 {
                return Err("Girdi çok uzun.");
            }
            json!({"path":eminhub_desktop::vault::capture(Path::new(arg(1)?),&serde_json::from_slice(&bytes).map_err(|_|"Geçersiz JSON")?)?})
        }
        "index" if arg(4)? == "--approve" => {
            eminhub_desktop::semantic::build(&root()?, Path::new(arg(2)?), arg(3)?)?
        }
        "semantic" | "hybrid" => Value::Array(eminhub_desktop::semantic::query(
            &root()?,
            Path::new(arg(2)?),
            arg(3)?,
            arg(4)?,
            cmd == "hybrid",
        )?),
        "notes-restore" if arg(3)? == "--approve" => {
            eminhub_desktop::notes::restore(Path::new(arg(1)?), Path::new(arg(2)?))?
        }
        "checkpoint" if a.len() >= 5 && a.last().is_some_and(|v| v == "--approve") => {
            checkpoint::create(&root()?, &a[3..a.len() - 1], Path::new(arg(2)?))?
        }
        "checkpoint-review" => checkpoint::review(&root()?, Path::new(arg(2)?))?,
        "chat" | "auto" | "route" => {
            let text = arg(2)?;
            let name = if cmd == "chat" {
                arg(1)?.to_owned()
            } else {
                use eminhub_desktop::routing;
                let route =
                    routing::select(text, &routing::load(Path::new(arg(1)?))?, &model::models()?)?;
                if cmd == "route" {
                    println!("{route}");
                    return Ok(());
                }
                route["model"]
                    .as_str()
                    .ok_or("Yönlendirme modeli eksik.")?
                    .to_owned()
            };
            let request = eminhub_desktop::chat::prompt(
                &json!({"model":name,"draft":text,"history":[],"fast":a.get(3).is_some_and(|x|x=="--fast")}),
            )?;
            model::ask(&request, &false.into(), |s| {
                print!("{s}");
                let _ = std::io::stdout().flush();
            })?;
            println!();
            return Ok(());
        }
        "assets" => eminhub_desktop::assets::verify(&root()?, true, a.get(2).map(Path::new))?,
        "profile-check" => {
            eminhub_desktop::profile::load(Path::new(arg(1)?))?;
            json!({"valid":true})
        }
        "profile-create" if arg(3)? == "--approve" => eminhub_desktop::profile::create(
            Path::new(arg(1)?),
            arg(2)?,
            &model::models()?,
            false,
            false,
        )?,
        "metrics" => {
            eminhub_desktop::metrics::report(&eminhub_desktop::metrics::load(Path::new(arg(1)?))?)?
        }
        "measure" if arg(3)? == "--approve" => {
            use eminhub_desktop::metrics;
            let rows = if arg(1)? == "-" {
                vec![]
            } else {
                metrics::load(Path::new(arg(1)?))?
            };
            let mut bytes = vec![];
            std::io::stdin()
                .take(65537)
                .read_to_end(&mut bytes)
                .map_err(|_| "Girdi hatası")?;
            if bytes.len() > 65536 {
                return Err("Boyut aşıldı.");
            }
            metrics::record(
                rows,
                &serde_json::from_slice(&bytes).map_err(|_| "Geçersiz JSON")?,
                Path::new(arg(2)?),
            )?
        }
        "code-map" => eminhub_desktop::code_map::discover(
            &root()?,
            a.get(2).map(String::as_str).unwrap_or(""),
        )?,
        "files" => json!(root()?.list(100)),
        "read" => json!(root()?.read(arg(2)?)?),
        "search" | "ranked" => json!(root()?.search(arg(2)?, 20, cmd == "ranked")?),
        "search-status" | "ranked-status" => {
            let (rows, limited) =
                root()?.search_with_status(arg(2)?, 20, cmd == "ranked-status")?;
            json!({"rows":rows,"searchLimited":limited})
        }
        "mcp" => return mcp::serve(&root()?).map_err(|_| "MCP bağlantısı kapandı."),
        "note-add" if arg(3)? == "--approve" => {
            json!({"id":Notes::open(Path::new(arg(1)?))?.add(arg(2)?)?})
        }
        "notes" | "notes-backup" => {
            let db = Notes::read_only(Path::new(arg(1)?))?;
            if cmd == "notes" {
                Value::Array(db.find(a.get(2).map(String::as_str).unwrap_or(""), false)?)
            } else {
                db.backup()?
            }
        }
        "handoff-review" => handoff::review_task(&root()?, Path::new(arg(2)?))?,
        "handoff" | "handoff-save" => {
            if cmd == "handoff-save" && arg(3)? != "--approve" {
                return Err("Onay gerekli.");
            }
            let mut data = Vec::new();
            std::io::stdin()
                .take(65537)
                .read_to_end(&mut data)
                .map_err(|_| "Okuma hatası")?;
            if data.len() > 65536 {
                return Err("Girdi çok büyük");
            }
            let request = serde_json::from_slice(&data).map_err(|_| "Geçersiz JSON")?;
            if cmd == "handoff-save" {
                handoff::save_task(&root()?, &request, Path::new(arg(2)?))?
            } else {
                handoff::preview(&request)?
            }
        }
        _ => return Err("Komutu veya onay seçeneğini kontrol et. --help"),
    };
    println!("{value}");
    Ok(())
}
fn main() {
    if let Err(e) = run(&std::env::args().skip(1).collect::<Vec<_>>()) {
        eprintln!("{e}");
        std::process::exit(1)
    }
}
