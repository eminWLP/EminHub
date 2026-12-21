"""Capture the real Studio WebView with disposable, synthetic example data.

Build the opt-in automation binary first. Existing images are never overwritten
unless --replace is supplied. The screenshots contain the WebView viewport.
"""
import argparse
import base64
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_studio_recovery import (automation_environment, cdp_call, evaluate,
                                    log_tail, send_frame, stop_app, wait_for_webview)
from verify_studio_ui import READY, wait_js

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = [
    {
        "title": "Kıyı Araştırma Notları",
        "goal": "Kıyı gözlemlerini tek bir proje defterinde toplamak.",
        "result": "İlk gözlem kayıtları ve kaynak listesi düzenlendi.",
        "source": "Gözlem listesi · örnek veri",
        "next": "Eksik gözlemleri kaynak listesiyle karşılaştır.",
        "tasks": ["Gözlem notlarını gözden geçir", "Kaynak listesini doğrula"],
    },
    {
        "title": "Yayın Takvimi",
        "goal": "Aylık içerik planını hazırlamak.",
        "result": "İlk taslak oluşturuldu.",
        "source": "İçerik taslağı · örnek veri",
        "next": "Başlıkları sırala.",
        "tasks": ["Taslak başlıklarını seç"],
    },
    {
        "title": "Veri Görselleştirme",
        "goal": "Örnek verileri okunabilir grafiklere dönüştürmek.",
        "result": "Örnek veri kümesi hazırlandı.",
        "source": "Örnek veri kümesi",
        "next": "Grafik etiketlerini kontrol et.",
        "tasks": ["Grafik etiketlerini kontrol et", "Renkleri gözden geçir"],
    },
]


def ui(sock, expression):
    return evaluate(sock, expression, 41)


def capture(sock, destination, replace):
    cdp_call(sock, "Runtime.evaluate", {
        "expression": "document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))",
        "awaitPromise": True,
    }, 42)
    data = cdp_call(sock, "Page.captureScreenshot", {"format": "png", "fromSurface": True}, 43)["data"]
    png = base64.b64decode(data, validate=True)
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("WebView did not return a PNG")
    with destination.open("wb" if replace else "xb") as image:
        image.write(png)
    print(f"Captured {destination} ({len(png)} bytes)")


def seed_project(sock, app, example):
    data = json.dumps(example, ensure_ascii=True)
    if ui(sock, "(()=>{document.getElementById('bNew').click();return !document.getElementById('bForm').hidden})()") is not True:
        raise RuntimeError("Could not open the project form")
    ui(sock, """((sample)=>{
      const by=id=>document.getElementById(id);
      for(const key of ['title','goal','result','source','next']){
        const el=by('b'+key[0].toUpperCase()+key.slice(1));
        el.value=sample[key];el.dispatchEvent(new Event('input',{bubbles:true}));
      }
      for(const task of sample.tasks){by('bTaskName').value=task;by('bAddTask').click()}
      by('bForm').requestSubmit();return true;
    })(%s)""" % data)
    title = json.dumps(example["title"], ensure_ascii=True)
    wait_js(sock, app, f"document.getElementById('bStatus').textContent.startsWith('Kaydedildi') && "
            f"[...document.getElementById('bProjects').querySelectorAll('button')].some(b=>b.textContent==={title})")


def run(exe, output, replace=False):
    output.mkdir(parents=True, exist_ok=True)
    for name in ("studio-chat.png", "studio-projects.png"):
        if not replace and (output / name).exists():
            raise FileExistsError(f"{output / name} exists; use --replace to regenerate")
    # Reserve a loopback port without listening so no real Ollama instance is contacted.
    with socket.socket() as offline, tempfile.TemporaryDirectory(prefix="eh-screenshots-", ignore_cleanup_errors=True) as folder:
        offline.bind(("127.0.0.1", 0))
        base = Path(folder).resolve()
        env = automation_environment(base)
        env.update(EMINHUB_NAME="Studio", EMINHUB_OLLAMA_PORT=str(offline.getsockname()[1]))
        stdout, stderr = base / "stdout.log", base / "stderr.log"
        with stdout.open("wb") as out, stderr.open("wb") as err:
            app = subprocess.Popen([str(exe.resolve()), "--ui-automation", str(base)],
                                   env=env, stdout=out, stderr=err)
            details = {}
            try:
                with wait_for_webview(app, base / "webview", details, ready=READY) as sock:
                    cdp_call(sock, "Emulation.setDeviceMetricsOverride", {
                        "width": 1150, "height": 780, "deviceScaleFactor": 1, "mobile": False,
                    }, 40)
                    wait_js(sock, app, "document.getElementById('status').textContent==='Çevrimdışı'")
                    # Use the actual chat renderer with a clearly synthetic example exchange.
                    example = {"messages": [
                        {"role": "user", "content": "Bir araştırma projesine başlarken nasıl ilerleyebilirim?"},
                        {"role": "assistant", "content": "## Başlangıç planı\n\n1. Araştırma sorusunu tek cümlede yaz.\n2. Kaynakları ve doğrulama ölçütlerini belirle.\n3. İlk bulguları proje defterine kaydet.\n\nBir sonraki adımı Projelerim bölümünde takip edebilirsin."},
                    ]}
                    snapshot = {"version": 1, "active": 0, "chats": [{**example, "draft": "", "model": ""}]}
                    ui(sock, f"mergeSnapshot({json.dumps(snapshot, ensure_ascii=True)}); note(); document.activeElement?.blur(); true")
                    wait_js(sock, app, "document.querySelectorAll('#messages article').length===2")
                    capture(sock, output / "studio-chat.png", replace)
                    ui(sock, "document.getElementById('boardHome').click(); true")
                    wait_js(sock, app, "!document.getElementById('bHome').hidden && !document.getElementById('bFields').disabled")
                    for example in reversed(EXAMPLES):
                        seed_project(sock, app, example)
                    ui(sock, "document.getElementById('bToday').click(); true")
                    wait_js(sock, app, "!document.getElementById('bHome').hidden && document.getElementById('bFocus').textContent==='Kıyı Araştırma Notları'")
                    capture(sock, output / "studio-projects.png", replace)
                    send_frame(sock, 1, json.dumps({"id": 44, "method": "Runtime.evaluate",
                                                    "params": {"expression": "send('exit')"}}).encode())
                if app.wait(timeout=30) != 0:
                    raise RuntimeError(f"EminHub exited with code {app.returncode}")
            except Exception as error:
                stop_app(app)
                raise RuntimeError(f"{error}; {details}; stdout={log_tail(stdout)!r}; stderr={log_tail(stderr)!r}") from error
            finally:
                stop_app(app)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "desktop/target/release/EminHub.exe")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/screenshots")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    run(args.exe, args.output, args.replace)
