"""Offline checks for the local agent contract. Run from any directory."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"gorev-akisi", "arayuz-kalite", "kota-ve-model-yonlendirme",
          "development", "memory-review", "portability", "vault-continuity"}
LIMIT = 2 * 1024 * 1024
PRIVATE = re.compile(
    r"(^|/)(?:\.env[^/]*|\.ssh|\.aws|\.gnupg|\.netrc|\.npmrc|\.pypirc|"
    r"id_[^/]+|private|[^/]*\.(?:pem|key|p12|pfx|ppk|kdbx|jks)|"
    r"[^/]*(?:credential|password|secret|token|api[-_]?key|private[-_]?key)[^/]*|"
    r"(?:identity|kimlik)(?:\.[^/]*)?)"
    r"(/|$)", re.I)
LEAK = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"\b(?:gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{40,}|"
    rb"sk-[a-z0-9_-]{24,}|AKIA[A-Z0-9]{16})\b|"
    rb"""(?:api[_-]?key|access[_-]?token|password|secret|auth[_-]?token)["']?[ \t]*[:=][ \t]*["']?[a-z0-9_+./=-]{12,}""",
    re.I)


def regular(root, name):
    if Path(name).anchor or ".." in Path(name).parts or "\\" in name:
        raise ValueError("Geçersiz yol")
    path = root
    for part in Path(name).parts:
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Bağlantılı yol reddedildi")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Normal dosya bekleniyor")
    return path


def document(root, name, size, lines):
    path = regular(root, name)
    with path.open("rb") as source:
        data = source.read(size + 1)
    if len(data) > size:
        raise ValueError(f"Belge {size} bayt sınırını aştı")
    text = data.decode("utf-8-sig")
    if not text.strip() or len(text.splitlines()) > lines:
        raise ValueError(f"Boş belge veya {lines} satır sınırı aşıldı")
    return text


def contract(root):
    document(root, "AGENTS.md", 2048, 24)
    # A local index is optional. Never parse personal notes or follow their links.
    try:
        size = regular(root, "hafiza/dizin.md").stat().st_size
    except FileNotFoundError:
        size = None
    if size is not None and not 0 < size <= 4096:
        raise ValueError("Yerel dizin boş veya 4096 bayt sınırını aştı")
    document(root, "hafiza/kararlar-sablon.md", 1024, 16)
    folders = {p.name for p in (root / "skills").iterdir() if p.is_dir() and not p.name.startswith(".")}
    if not SKILLS <= folders:
        raise ValueError("Gerekli tarif eksik")
    for name in sorted(folders):
        if not re.fullmatch("[a-z0-9-]+", name) or PRIVATE.search(name):
            raise ValueError("Tarif dizin adı geçersiz")
        skill = document(root, f"skills/{name}/SKILL.md", 4096, 64)
        if f"name: {name}" not in skill.splitlines():
            raise ValueError("Tarif adı klasörle eşleşmiyor")
    print(f"OK harita, şablon ve {len(folders)} tarif. Yerel dizin: " + ("yok" if size is None else "boyut uygun"))


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True, timeout=30).stdout


# Only the exact synthetic test lines are exempt. Additional matches still fail.
FIXTURES = {
    "desktop/src/handoff.rs": {
        "60a912ac0c4faceff1990cebba4279513e6565b5c61d83c0b47c7485cfef4643",
        "3af8c805c365a3a62e0095a54063291687ac96b71569f4cd7cac9b2722e621c1",
    },
    "desktop/tests/python_contracts.rs": {
        "584bd5f1804a04532dbf9ff7f28e4483044c56cb17938d3ab47b9a53a6106b62",
    },
    "scripts/verify_rust.py": {
        "6fefc2bc0bb882d582bd1bbf570509bbaea44e9ee5d970ebd2902215eecdbc9d",
        "3d5b9dd0b9047bddefca44a95ba8c4fb1bfdda036a63051702b6df771f6d8822",
    },
    "tests/test_clone.py": {
        "d8c2a8f7fcd8c667abc7169180a3985adaa1ac978a626c9046faa82f0a632dc1",
        "3d4a10fee2997b4ceeebf460731eabf9fa88ddf722c9203d3dce9f0fbe9785fd",
        "60d403eafc840aff70f920058100bbe686ac3d0f67772df0d2d50bef3ab1c858",
    },
    "tests/test_handoff.py": {
        "79c2b6e17bcfab4c33ba21498eaa820b6123af0782e240289b8b592c783034a8",
        "6671e4678d78be4b6121b617d9171ea79edcfbacc38ee2cb77f9ae1d696e9c19",
        "7f07b779e3d6777dd494c019fe3b4ff2c2178db4ea635b81434ba2c44fd6f866",
    },
}


def leak(name, data):
    allowed = FIXTURES.get(name, ())
    if not allowed:
        return bool(LEAK.search(data))
    return any(LEAK.search(line) and hashlib.sha256(line).hexdigest() not in allowed
               for line in data.splitlines())


def scan(root):
    entries = git(root, "ls-files", "--stage", "-z").split(b"\0")
    checked = 0
    for entry in filter(None, entries):
        meta, raw = entry.split(b"\t", 1)
        mode, oid, stage = meta.decode("ascii").split()
        name = raw.decode("utf-8")
        local = name.casefold().startswith(("memory/", "hafiza/", "assets/raw/", "assets/files/"))
        public = name == "templates/memory/identity.md" and oid == "c1bf4322452eb37c01e6044af2e7e334f8986982"
        if (PRIVATE.search(name) and not public) or (local and name != "hafiza/kararlar-sablon.md"):
            raise ValueError("Git dizininde yasak dosya adı, içerik açılmadı")
        if mode not in ("100644", "100755") or stage != "0":
            raise ValueError("Bağlantı veya çözümlenmemiş Git kaydı")
        path = regular(root, name)
        if path.stat().st_size > LIMIT:
            raise ValueError("Git dosyası 2 MiB tarama sınırını aşıyor")
        with path.open("rb") as stream:
            current = stream.read(LIMIT + 1)
        # Reuse a byte-identical Git blob instead of spawning two processes per file.
        header = f"blob {len(current)}\0".encode()
        same = hashlib.sha1(header + current, usedforsecurity=False).hexdigest() == oid
        if public and not same and current.replace(b"\r\n", b"\n") != git(root, "cat-file", "blob", oid):
            raise ValueError("Genel şablon değişmiş")
        if len(current) > LIMIT or leak(name, current):
            raise ValueError(f"Olası sızıntı, Git sıra no {checked + 1}. İçerik gizlendi")
        if not same and (int(git(root, "cat-file", "-s", oid)) > LIMIT
                         or leak(name, git(root, "cat-file", "blob", oid))):
            raise ValueError(f"Olası sızıntı, Git sıra no {checked + 1}. İçerik gizlendi")
        checked += 1
    if not checked:
        raise ValueError("Git dizini boş")
    print(f"OK Git taraması: {checked} dosya (indeks ve çalışma kopyası)", flush=True)


def tests(root):
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")
    # The scanner needs the caller's index. Tests create their own temporary repos.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_PREFIX"):
        env.pop(key, None)
    result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            timeout=240)
    count = re.search(rb"(?m)^Ran (\d+) tests? in ", result.stderr)
    if result.returncode or not count or int(count[1]) == 0:
        raise ValueError("Python testleri tamamlanamadı veya başarısız")
    skipped = re.search(rb"OK \(skipped=(\d+)\)", result.stderr)
    print(f"OK unittest: {int(count[1])} test, {int(skipped[1]) if skipped else 0} atlandı")


def studio(root):
    commands = (
        [sys.executable, "scripts/check_test_matrix.py"],
        ["cargo", "clippy", "--manifest-path", "desktop/Cargo.toml", "--locked",
         "--offline", "--all-targets", "--", "-D", "warnings"],
        [sys.executable, "scripts/verify_studio_source.py"],
    )
    for command in commands:
        print("Kontrol", command[1], flush=True)
        subprocess.run(command, cwd=root, check=True)


def main(root=ROOT, *, include_studio=False):
    checks = (contract, scan, tests) + ((studio,) if include_studio else ())
    for check in checks:
        try:
            check(root)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            reason = str(error) if type(error) is ValueError else type(error).__name__
            print(f"HATA {check.__name__}: {reason}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", action="store_true", help="Rust, WebView2 ve temiz paket kontrolü")
    raise SystemExit(main(include_studio=parser.parse_args().studio))
