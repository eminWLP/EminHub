"""Exercise raw IPC, chat paging and responsive layouts in the disposable WebView."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

# -I excludes the script directory. Import only the adjacent verification helper.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_studio_recovery import (automation_environment, cdp_call, evaluate, log_tail,
                                    send_frame, stop_app, wait_for_webview, wait_tick)

ROOT = Path(__file__).resolve().parents[1]
MIB = 1024 * 1024
READY = "typeof state!=='undefined' && state.recoveryReady===true && !!state.current"


def working_set(pid):
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in
            ("peak", "current", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.current, counters.peak
    finally:
        kernel.CloseHandle(handle)


def wait_js(sock, app, expression, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if app.poll() is not None:
            raise RuntimeError(f"EminHub exited during UI test: {app.returncode}")
        if evaluate(sock, expression, 10) is True:
            return
        wait_tick(app, deadline)
    raise RuntimeError(f"UI condition timed out: {expression}")


def check_layout(sock, app, compact, scaled):
    if scaled:
        cdp_call(sock, "Emulation.setDeviceMetricsOverride",
                 {"width": 620, "height": 510, "deviceScaleFactor": 2, "mobile": False}, 11)
    result = evaluate(sock, """(() => {
      const r=document.getElementById('send').getBoundingClientRect();
      const t=document.getElementById('toggle').getBoundingClientRect();
      const input=document.getElementById('input').getBoundingClientRect();
      const color=getComputedStyle(document.getElementById('send'));
      return {width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,
        send:r.width>0&&r.height>0&&r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight+1,
        input:input.width>0&&input.height>0&&input.left>=0&&input.right<=innerWidth+1&&input.bottom<=innerHeight+1,
        toggle:t.width>0&&t.left>=0&&t.right<=innerWidth+1,
        foreground:color.color,background:color.backgroundColor};
    })()""", 12)
    if not result["send"] or not result["input"] or not result["toggle"] or result["scrollWidth"] > result["width"] + 1:
        raise RuntimeError(f"Clipped UI: {result}")
    def luminance(color):
        import re
        values = [int(n) / 255 for n in re.findall(r"\d+", color)[:3]]
        values = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return sum(a * b for a, b in zip(values, (.2126, .7152, .0722)))
    a, b = sorted((luminance(result["foreground"]), luminance(result["background"])))
    if (b + .05) / (a + .05) < 4.5:
        raise RuntimeError(f"Send button contrast is too low: {result}")
    # In compact layout the sidebar is opened through the navigation toggle.
    for button, dialog, close in (("settings", "prefs", "close"),
                                  ("research", "tools", "dismiss"), ("brain", "vault", "vaultClose")):
        expression = """(() => {
          const by=id=>document.getElementById(id);
          if(getComputedStyle(document.querySelector('aside')).display==='none')by('toggle').click();
          if(['research','brain'].includes(BUTTON))by('extras').open=true;
          by(BUTTON).click();const d=by(DIALOG),r=d.getBoundingClientRect();
          const exit=by(CLOSE);exit.scrollIntoView({block:'nearest'});
          const e=exit.getBoundingClientRect();
          const ok=d.open&&r.width>0&&r.height>0&&r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1
            &&e.width>0&&e.height>0&&e.top>=0&&e.bottom<=innerHeight+1;
          if(d.open)by(CLOSE).click();return ok;
        })()""".replace("BUTTON", json.dumps(button)).replace("DIALOG", json.dumps(dialog)).replace("CLOSE", json.dumps(close))
        if evaluate(sock, expression, 13) is not True:
            raise RuntimeError(f"Dialog not accessible: {dialog}, compact={compact}, scaled={scaled}")
    if evaluate(sock, """(() => {
      const by=id=>document.getElementById(id);
      if(getComputedStyle(document.querySelector('aside')).display==='none')by('toggle').click();
      by('boardHome').click();return !by('board').hidden&&by('bNew').getBoundingClientRect().width>0;
    })()""", 14) is not True:
        raise RuntimeError("Project board could not be opened")
    wait_js(sock, app, "!!document.getElementById('bNew')")
    evaluate(sock, "document.getElementById('bChat').click(); true", 15)
    if evaluate(sock, """(() => {
      document.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}));
      const open=document.getElementById('vault').open;
      document.getElementById('vaultClose').click();return open;
    })()""", 25) is not True:
        raise RuntimeError("Ctrl+K did not open the vault")
    if scaled:
        cdp_call(sock, "Emulation.clearDeviceMetricsOverride", {}, 16)
    print(f"UI layout passed: compact={compact}, simulated DPI={scaled}, viewport={result['width']}x{result['height']}.")


def check_paging(sock):
    result = evaluate(sock, """(() => {
      const original=state.current.messages;
      state.current.messages=Array.from({length:95},(_,i)=>({role:'user',content:'Mesaj '+i}));
      render();
      const box=document.getElementById('messages'), first=box.querySelectorAll('article').length;
      box.querySelector('.messagePage').click();
      const older=box.querySelectorAll('article').length;
      [...box.querySelectorAll('.messagePage')].find(b=>b.textContent==='Sonraki mesajlar').click();
      const latest=box.lastElementChild.textContent==='Mesaj 94';
      state.current.messages=original;render();return {first,older,latest};
    })()""", 17)
    if result != {"first": 40, "older": 40, "latest": True}:
        raise RuntimeError(f"Chat paging failed: {result}")


def check_load(sock, app):
    cdp_call(sock, "HeapProfiler.collectGarbage", {}, 18)
    heap_before = cdp_call(sock, "Runtime.getHeapUsage", {}, 19)["usedSize"]
    host_before, _ = working_set(app.pid)
    evaluate(sock, """(() => {
      const original=window.receive, seen=new Set();
      const audit=window.__ehAudit={count:0,bad:0,heartbeat:false,large:0,original,seen};
      window.receive=v=>{
        if(!Number.isSafeInteger(v?.id)||v.id<1000000||v.id>1001001)return original(v);
        if(seen.has(v.id)||v.type!=='done'||!v.error)audit.bad++;
        seen.add(v.id);audit.count=seen.size;
        if(v.id>=1001000){if(v.code!=='too_large')audit.bad++;audit.large++}
      };
      setTimeout(()=>{audit.heartbeat=true;document.getElementById('settings').click();
        audit.dialog=document.getElementById('prefs').open;document.getElementById('close').click()},0);
      for(let i=0;i<1000;i++){
        const id=1000000+i;
        window.ipc.postMessage('EH1|send|'+id+'||||\\n'+JSON.stringify({cmd:'send',id}));
      }
      let n=0;
      function large(){
        const id=1001000+n++;
        window.ipc.postMessage('EH1|send|'+id+'||||\\n'+'x'.repeat(21*1024*1024));
        if(n<2)setTimeout(large,0);
      }
      setTimeout(large,0);return true;
    })()""", 20)
    try:
        wait_js(sock, app, "window.__ehAudit?.count===1002 && window.__ehAudit.heartbeat", timeout=120)
    except RuntimeError as error:
        audit = evaluate(sock, """(() => {
          const a=window.__ehAudit;if(!a)return null;
          return {count:a.count,bad:a.bad,large:a.large,heartbeat:a.heartbeat,dialog:a.dialog,
            missing:Array.from({length:1002},(_,i)=>1000000+i).filter(id=>!a.seen.has(id)).slice(0,40)};
        })()""", 26)
        raise RuntimeError(f"{error}; raw IPC audit: {audit}") from error
    result = evaluate(sock, """(() => {
      const a=window.__ehAudit;window.receive=a.original;
      return {count:a.count,bad:a.bad,large:a.large,dialog:a.dialog};
    })()""", 21)
    if result != {"count": 1002, "bad": 0, "large": 2, "dialog": True}:
        raise RuntimeError(f"Raw IPC replies or UI heartbeat failed: {result}")
    evaluate(sock, "delete window.__ehAudit; true", 22)
    cdp_call(sock, "HeapProfiler.collectGarbage", {}, 23)
    heap_after = cdp_call(sock, "Runtime.getHeapUsage", {}, 24)["usedSize"]
    host_after, host_peak = working_set(app.pid)
    if heap_after - heap_before > 64 * MIB or host_after - host_before > 192 * MIB or host_peak - host_before > 384 * MIB:
        raise RuntimeError(f"Memory budget exceeded: JS {heap_before}/{heap_after}, host {host_before}/{host_after}/{host_peak}")
    print(f"Raw IPC passed: {result['count']} correlated replies, 2 oversized; "
          f"JS heap {heap_before}/{heap_after}, host working set {host_before}/{host_after}, peak {host_peak} bytes.")


def run(exe, compact=False, scaled=False):
    with tempfile.TemporaryDirectory(prefix="eh-ui-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        env = automation_environment(base)
        stdout, stderr = base / "stdout.log", base / "stderr.log"
        with stdout.open("wb") as out, stderr.open("wb") as err:
            args = [str(exe.resolve()), "--ui-automation", str(base)]
            if compact:
                args.append("--compact")
            app = subprocess.Popen(args, env=env, stdout=out, stderr=err)
            details = {}
            try:
                with wait_for_webview(app, base / "webview", details, ready=READY) as sock:
                    check_layout(sock, app, compact, scaled)
                    check_paging(sock)
                    if not compact:
                        check_load(sock, app)
                    send_frame(sock, 1, json.dumps({"id": 30, "method": "Runtime.evaluate",
                                                    "params": {"expression": "send('exit')"}}).encode())
                if app.wait(timeout=30) != 0:
                    raise RuntimeError(f"EminHub exit code {app.returncode}")
            except Exception as error:
                stop_app(app)
                raise RuntimeError(f"{error}; {details}; stdout={log_tail(stdout)!r}; stderr={log_tail(stderr)!r}") from error
            finally:
                stop_app(app)


if __name__ == "__main__":
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "desktop/target/release/EminHub.exe"
    for compact, scaled in ((False, False), (True, False), (True, True)):
        run(exe, compact, scaled)
