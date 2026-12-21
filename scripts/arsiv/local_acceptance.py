"""Explicit offline production fixtures. Run from repository root after cargo build."""
import base64
import csv
import hashlib
import json
import platform
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

CLI = Path("desktop/target/debug/eminhub-cli.exe").resolve(strict=True)
OUT = Path(tempfile.mkdtemp(prefix="acceptance-", dir="dist")).resolve()
if not __debug__:
    raise RuntimeError("Tests require assertions")


def call(*args, data=None, ok=True):
    result = subprocess.run([CLI, *args], input=json.dumps(data).encode(),
                            capture_output=True, timeout=6)
    assert (result.returncode == 0) == ok
    if ok:
        return json.loads(result.stdout)


def discovery():
    assert "word-count" in [m["id"] for m in call("capabilities")["manual"]]
    scores = []
    for version in ["v1", "v2", "v1"]:
        cases = [("iki söz", 2), ("a\u00a0b", 2), ("", 0), ("a\u2003b", 2)]
        scores.append(sum(call("word-count", version, data={"text": text})["words"] == n
                          for text, n in cases))
    assert scores == [2, 4, 2]
    for payload in [{"text": 9}, {"text": "x", "approved": True}, {"path": "../"}]:
        call("word-count", "v2", data=payload, ok=False)
    call("word-count", "latest", data={"text": "a"}, ok=False)
    return scores


def report():
    source = OUT / "evidence"
    source.mkdir()
    path = source / "counts.csv"
    path.write_text("day,items\n2026-12-17,12\n2026-12-18,8\n2026-12-19,15\n")
    call("read", source, "../other.csv", ok=False)
    call("read", source, "missing.csv", ok=False)
    (source / "counts.txt").write_bytes(path.read_bytes())
    raw = call("read", source, "counts.txt")
    rows = list(csv.DictReader(raw.splitlines()))
    total = sum(int(row["items"]) for row in rows)
    assert total == 35
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    bars = "".join(f'<p>{r["day"]} <meter max="16" value="{r["items"]}"></meter> {r["items"]}</p>'
                   for r in rows)
    html = f"""<!doctype html><meta charset=utf-8 lang=tr><title>Üretim</title>
<style>body{{max-width:40rem;margin:8% auto;font:18px system-ui;color:#142843}}
meter{{width:45%;margin:0 1rem}}small{{overflow-wrap:anywhere}}</style>
<h1>Üç günde {total} parça</h1><strong>Sentetik üretim günlüğü</strong>{bars}
<p>19 Aralık en yüksek gün (satır 4). Üretim her gün artmadı. 18 Aralık'ta
dört parça azaldı (satırlar 2–3). Üç günle uzun vadeli eğilim belirlenemez.</p>
<a href="evidence/counts.csv">Kaynak · 19 Aralık 2026</a><p><small>{digest}</small></p>"""
    (OUT / "report.html").write_text(html, encoding="utf8")
    return total


def native():
    """Only our own message-only Win32 control. Never send keyboard input."""
    import ctypes as c
    from ctypes import wintypes as w
    u = c.WinDLL("user32", use_last_error=True)
    u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                                 c.c_int, c.c_int, c.c_int, c.c_int,
                                 w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
    u.CreateWindowExW.restype = w.HWND
    u.GetFocus.restype = w.HWND
    u.DestroyWindow.argtypes = [w.HWND]
    u.SetWindowTextW.argtypes = [w.HWND, w.LPCWSTR]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    hwnd = u.CreateWindowExW(0, "STATIC", "idle", 0, 0, 0, 0, 0, -3, None, None, None)
    if not hwnd:
        raise c.WinError(c.get_last_error())
    try:
        def update(target, focus, deadline, cancelled, text):
            if target != hwnd or focus != u.GetFocus() or cancelled or time.monotonic() >= deadline:
                return False
            return bool(u.SetWindowTextW(hwnd, text))
        focus = u.GetFocus()
        end = time.monotonic() + 1
        assert update(hwnd, focus, end, False, "verified")
        assert not update(None, focus, end, False, "wrong")
        assert not update(hwnd, hwnd, end, False, "stale focus")
        assert not update(hwnd, focus, 0, False, "late")
        assert not update(hwnd, focus, end, True, "cancel")
        buf = c.create_unicode_buffer(32)
        assert u.GetWindowTextW(hwnd, buf, 32) and buf.value == "verified"
        return buf.value
    finally:
        u.DestroyWindow(hwnd)


def browser():
    game = (Path(__file__).parent.parent / "orbit.html").read_text(encoding="utf8")
    (OUT / "orbit.html").write_text(game, encoding="utf8")
    process = subprocess.run([CLI.parent / "examples/orbit_check.exe"],
                             cwd=CLI.parent, timeout=22, capture_output=True, check=True)
    clip = json.loads(process.stdout)
    assert "error" not in clip, clip.get("error")
    data = base64.b64decode(clip.pop("data"))
    assert clip["width"] == 640 and clip["height"] == 360
    assert b"A_OPUS" in data and b"V_VP8" in data
    assert len(clip["pulses"]) == 3, clip
    import cv2
    import numpy as np
    path = OUT / "clip.webm"
    path.write_bytes(data)
    video = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = video.read()
        if not ok:
            break
        assert frame.shape == (360, 640, 3)
        blue, green, red = cv2.split(frame)
        xs = np.where((red > 215) & (blue < 150) & (green < 190))[1]
        if len(xs):
            frames.append((video.get(cv2.CAP_PROP_POS_MSEC)/1000, float(xs.mean())))
    video.release()
    clip["frames"] = len(frames)
    assert len(frames) >= 25 and frames[-1][1] > 550, clip
    offsets = [abs(next(t for t, x in frames if x >= 323+83*i) - pulse)
               for i, pulse in enumerate(clip["pulses"])]
    clip["offsets"] = offsets
    assert max(offsets) < .20, clip
    for channel in ("atlas", "luna"):
        dest = OUT / channel
        dest.mkdir()
        (dest / "demo.webm").write_bytes(data)
        (dest / "package.json").write_text(json.dumps(dict(
            channel=channel, title="Orbit", audience="Prototype testers",
            description="Three pulses / synthetic AV check", scheduled=None,
            source="orbit.html / original generated shapes and tones", license="internal",
            sha256=hashlib.sha256(data).hexdigest(), analytics={"views": None},
            upload=False, publish=False, retry=False)))
        assert json.loads((dest / "package.json").read_text())["channel"] == channel
    return clip


if __name__ == "__main__":
    print(OUT, flush=True)
    failed = 0
    for fn, expected in [(discovery, "2/4,4/4,2/4"), (native, "verified"),
                         (report, "35"), (browser, "win/loss,640x360 VP8/Opus")]:
        start = time.monotonic()
        entry = dict(test=fn.__name__, expected=expected, environment=platform.platform(),
                     python=platform.python_version(), input="synthetic", kind="integration",
                     cli_sha256=hashlib.sha256(CLI.read_bytes()).hexdigest(), cost_try=0, interventions=0)
        try:
            entry.update(result=fn(), status="pass")
        except Exception as error:
            import traceback
            traceback.print_exc()
            entry.update(status="failed", error=type(error).__name__)
            failed += 1
        entry.update(seconds=time.monotonic()-start, harness_rss=psutil.Process().memory_info().rss)
        with (OUT / "results.jsonl").open("a") as log:
            print(json.dumps(entry), file=log)
        print(entry["test"], entry["status"], entry.get("result"))
    raise SystemExit(bool(failed))
