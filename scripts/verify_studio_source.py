"""Build Studio from explicit local inputs in an empty directory (Windows)."""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    "desktop/Cargo.toml", "desktop/Cargo.lock", "desktop/build.rs", "desktop/README.md",
    "scripts/build-desktop.ps1", "scripts/package-studio.ps1", "scripts/studio-release.ps1",
    "scripts/verify_studio_cancel.py", "scripts/verify_studio_recovery.py", "scripts/verify_studio_ui.py", "scripts/orbit.html",
    "benchmarks/cases-validation-v2.json",
    *(f"desktop/src/{name}.rs" for name in (
        "archive assets board chat chat_archive checkpoint cli code_map decision delivery edit "
        "files free_ai gpu handoff ipc lib local main mcp metrics model notes profile "
        "project_draft read_only recovery research research_task routing search semantic tools "
        "vault workspace"
    ).split()),
    *(f"desktop/src/{name}.rs" for name in (
        "board/backup free_ai/preview ipc/approval ipc/fixtures ipc/handlers ipc/ingress ipc/router ipc/tests ipc/workers main_tests "
        "read_only/codex research_task/tests research_task/progress research_task/progress/jobs "
        "research_task/progress/production research_task/progress/scan research_task/progress/state "
        "research_task/progress/tests tools/edit_ops tools/handoff_ops tools/vault_ops "
        "tools/workspace_ops workspace/search"
    ).split()),
    *(f"desktop/src/{name}" for name in (
        "app.js board.css board.html board.js board_check.js bridge.js chat.js check.js code.js "
        "index.html research_task.js style.css tasks.js test_renderer.js tools.js vault.js"
    ).split()),
    *(f"desktop/tests/{name}.rs" for name in (
        "allowance decision_holdout fixtures/jsonl_worker local_build product_routes "
        "python_contracts validation workspace_identity"
    ).split()),
    *(f"benchmarks/validation_workspace/{name}.md" for name in
      "archive audio design editor index logs network queue release render".split()),
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage(root, target):
    if any(target.iterdir()):
        raise ValueError("Expected empty build directory")
    hashes = {}
    for name in INPUTS:
        src = root
        for part in Path(name).parts:
            src /= part
            info = src.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError(f"Linked input: {name}")
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"Invalid build input: {name}")
        dst = target / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as source, dst.open("xb") as dest:
            shutil.copyfileobj(source, dest)
        hashes[name] = digest(dst)
    return hashes


def check_inventory(folder, files, inventory):
    """A fresh install must contain exactly one release with the expected files."""
    if {path.name for path in folder.iterdir()} != set(files):
        raise ValueError("Unexpected installed files")
    size = 0
    for name, expected in files.items():
        path = folder / name
        if digest(path).upper() != expected.upper():
            raise ValueError("Installed file checksum mismatch")
        size += path.stat().st_size
    row = {"id": folder.name, "role": "current", "bytes": size, "files": len(files)}
    if inventory != {"releaseBytes": size, "unreferencedBytes": 0, "releases": [row]}:
        raise ValueError("Storage report differs from installed files")


def verify_install(work, package, checksum, version):
    root = work / "test-install"
    command = ["pwsh", "-NoProfile", "-NonInteractive", "-File", "scripts/studio-release.ps1",
               "-Root", str(root)]
    subprocess.run([*command, "-Action", "Install", "-Package", str(package),
                    "-Sha256", checksum], cwd=work, check=True, timeout=90)
    subprocess.run([*command, "-Action", "Status"], cwd=work, check=True, timeout=45)
    state = json.loads((root / "active.json").read_text("utf-8"))
    folder = root / state["current"]["id"]
    inventory = subprocess.check_output([*command, "-Action", "Storage"],
                                        cwd=work, timeout=45)
    check_inventory(folder, state["current"]["files"], json.loads(inventory))
    cli_version = subprocess.check_output([folder / "eminhub-cli.exe", "--version"],
                                          cwd=folder, text=True, timeout=15).strip()
    if cli_version != version:
        raise ValueError("Installed Studio version mismatch")
    subprocess.run([folder / "EminHub.exe", "--self-test"], cwd=folder, check=True,
                   timeout=45, creationflags=subprocess.CREATE_NO_WINDOW)
    return state["current"]["files"]


def main():
    with tempfile.TemporaryDirectory(prefix="eh-") as tmp:
        work = Path(tmp)
        hashes = stage(ROOT, work)
        version = tomllib.loads((work / "desktop/Cargo.toml").read_text("utf-8"))["package"]["version"]
        compiler = subprocess.check_output(["rustc", "-vV"], text=True, cwd=work)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::notice::Studio WebView2 checks pending", flush=True)
        subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", "scripts/build-desktop.ps1",
                        "-Preview", "-Offline"], cwd=work, check=True, stdin=subprocess.DEVNULL,
                       timeout=1200)
        print("Building disposable WebView automation host", flush=True)
        subprocess.run(["cargo", "build", "--locked", "--offline", "--release", "--features", "ui-automation",
                        "--bin", "EminHub", "--manifest-path", "desktop/Cargo.toml",
                        "--target-dir", "desktop/target"], cwd=work, check=True, timeout=600)
        automation = work / "desktop/target/release/EminHub.exe"
        loader = work / "dist/EminHub-Studio/WebView2Loader.dll"
        if loader.exists():
            shutil.copy2(loader, automation.parent / loader.name)
        print("Checking stream and device cancellation in packaged Studio", flush=True)
        subprocess.run([sys.executable, "-I", "scripts/verify_studio_cancel.py"],
                       cwd=work, check=True, timeout=110)
        subprocess.run([sys.executable, "-I", "scripts/verify_studio_recovery.py", str(automation)],
                       cwd=work, check=True, timeout=240)
        subprocess.run([sys.executable, "-I", "scripts/verify_studio_ui.py", str(automation)],
                       cwd=work, check=True, timeout=600)
        print("Checking packaged CLI and input hashes", flush=True)
        cli = work / "dist/EminHub-Studio/eminhub-cli.exe"
        reported = subprocess.check_output([cli, "--version"], cwd=work, text=True, timeout=15).strip()
        if reported != version:
            raise ValueError("Studio CLI version differs from Cargo.toml")
        if any(digest(work / name) != value for name, value in hashes.items()):
            raise ValueError("Source changed during build")
        package = work / "dist/EminHub-Studio-Windows-x64.zip"
        expected = package.with_suffix(".zip.sha256").read_text("ascii").split()[0].lower()
        if digest(package) != expected:
            raise ValueError("Package checksum mismatch")
        print("Installing in disposable test directory", flush=True)
        installed = verify_install(work, package, expected, version)
        out = ROOT / "dist" / "verified"
        out.mkdir(parents=True, exist_ok=True)
        dest = out / f"EminHub-Studio-{version}-{expected[:12]}.zip"
        if not dest.exists():
            with package.open("rb") as source, dest.open("xb") as target:
                shutil.copyfileobj(source, target)
        if digest(dest) != expected:
            raise ValueError("Copy checksum mismatch")
        report = dict(version=version, rustc=compiler, inputs=hashes, sha256=expected,
                      webview2={"normal": "passed", "compact": "passed", "installed": "passed",
                                "stream_cancel": "passed", "device_cancel": "passed",
                                "raw_ipc_and_layout": "passed"},
                      cli_version=reported, installed_files=installed)
        report_file = dest.with_suffix(".json")
        if report_file.exists():
            if json.loads(report_file.read_text("utf-8")) != report:
                raise ValueError("A different build report already exists for this ZIP")
        else:
            with report_file.open("x", encoding="utf-8") as file:
                json.dump(report, file, indent=2, sort_keys=True)
        print(dest)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::notice::Studio WebView2 checks passed (normal and compact)")


if __name__ == "__main__":
    main()
