"""Repository contracts checked without external tools."""

from collections import Counter
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "desktop/src"

# Reviewed line counts. Each file has a small, fixed allowance for maintenance.
SIZE_BASELINE = {
    "src/eminhub/gui_panels.py": 481,
    "src/eminhub/cli_commands.py": 445,
    "src/eminhub/semantic.py": 440,
}
SIZE_MARGIN = 20
NEW_FILE_LIMIT = 453
RUST_FILE_LIMIT = 500
PRODUCTION_UNWRAP_LIMIT = 0

def rust_mask(text):
    """Hide comments and literals while retaining offsets and line breaks."""
    out = list(text)
    i = 0
    while i < len(text):
        start = i
        if text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                i = len(text)
        elif text.startswith("/*", i):
            i += 2
            depth = 1
            while i < len(text) and depth:
                if text.startswith("/*", i):
                    depth += 1
                    i += 2
                elif text.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
        else:
            raw = re.match(r'(?:br|r)(#*)"', text[i:])
            char = re.match(r"'(?:\\.|[^'\\\n])'", text[i:])
            if raw:
                end = '"' + raw[1]
                pos = text.find(end, i + raw.end())
                i = len(text) if pos < 0 else pos + len(end)
            elif text[i] == '"':
                i += 1
                while i < len(text):
                    if text[i] == "\\":
                        i += 2
                    elif text[i] == '"':
                        i += 1
                        break
                    else:
                        i += 1
            elif char:
                i += char.end()
            else:
                i += 1
                continue
        for j in range(start, min(i, len(text))):
            if text[j] not in "\r\n":
                out[j] = " "
    return "".join(out)


def item_end(mask, start):
    match = re.search(r"[;{]", mask[start:])
    if not match:
        raise AssertionError("Unterminated Rust item")
    pos = start + match.start()
    if mask[pos] == ";":
        return pos + 1
    depth = 1
    for i in range(pos + 1, len(mask)):
        depth += (mask[i] == "{") - (mask[i] == "}")
        if not depth:
            return i + 1
    raise AssertionError("Unterminated Rust block")


def production_rust(text):
    if text.lstrip().startswith("#![cfg(test)]"):
        return ""
    mask = rust_mask(text)
    out = list(text)
    end = 0
    for match in re.finditer(r"#\[(?:cfg\(test\)|test)\]", mask):
        if match.start() < end:
            continue
        end = item_end(mask, match.end())
        out[match.start():end] = ["\n" if c == "\n" else " " for c in text[match.start():end]]
    return "".join(out)


class AiContractTests(unittest.TestCase):
    def test_source_file_size_budget(self):
        for name in SIZE_BASELINE:
            self.assertTrue((ROOT / name).is_file(), f"Size baseline file missing: {name}")
        for root in (SOURCE, ROOT / "src/eminhub"):
            for path in root.rglob("*"):
                if not path.is_file() or path.suffix not in {".rs", ".py", ".js", ".html", ".css"}:
                    continue
                name = path.relative_to(ROOT).as_posix()
                limit = (RUST_FILE_LIMIT if path.suffix == ".rs" else
                         SIZE_BASELINE[name] + SIZE_MARGIN if name in SIZE_BASELINE else NEW_FILE_LIMIT)
                count = len(path.read_text(encoding="utf-8-sig").splitlines())
                with self.subTest(path=name):
                    self.assertLessEqual(count, limit, f"{name}: {count} lines exceeds {limit}")

    def test_ipc_commands_match_contract(self):
        rust = (SOURCE / "ipc/router.rs").read_text(encoding="utf8")
        match = re.search(r"const COMMANDS:\s*&\[&str\]\s*=\s*&\[(.*?)\];", rust, re.S)
        self.assertIsNotNone(match, "IPC route list missing")
        commands = re.findall(r'"([A-Za-z][A-Za-z0-9]*)"', match[1])
        self.assertTrue(commands)
        doc = (ROOT / "docs/IPC_CONTRACT.md").read_text(encoding="utf8")
        self.assertIn("| `cmd` |", doc)
        table = doc.split("|---|---|---|---|---|---|", 1)[1].split("\n\n", 1)[0]
        rows = re.findall(r"^\| `([A-Za-z][A-Za-z0-9]*)` \|", table, re.M)
        self.assertEqual(Counter(commands), Counter(rows))
        self.assertEqual(len(commands), len(set(commands)), "Duplicate IPC command")

    def test_agents_paths_exist(self):
        text = (ROOT / "AGENTS.md").read_text(encoding="utf8")
        spans = re.findall(r"`([^`]+)`", text)
        paths = [token for span in spans for token in span.split()]
        checked = 0
        for path in paths:
            if "/" not in path and not path.endswith((".md", ".py", ".rs")):
                continue
            if path == "hafiza/dizin.md":
                continue  # Optional, Git-ignored local index.
            with self.subTest(path=path):
                target = (ROOT / path).resolve()
                self.assertTrue(target.is_relative_to(ROOT), "Path escapes repository")
                self.assertTrue(target.exists(), "Missing repository path")
                checked += 1
        self.assertGreater(checked, 0)

    def test_production_unwrap_and_expect_budget(self):
        violations = []
        for path in SOURCE.rglob("*.rs"):
            code = rust_mask(production_rust(path.read_text(encoding="utf8")))
            for match in re.finditer(r"\.\s*(?:unwrap|expect)\s*\(", code):
                line = code.count("\n", 0, match.start()) + 1
                violations.append(f"{path.relative_to(ROOT)}:{line}")
        self.assertLessEqual(len(violations), PRODUCTION_UNWRAP_LIMIT, "\n".join(violations))

    def test_production_forbidden_patterns(self):
        for path in SOURCE.rglob("*"):
            if not path.is_file() or path.suffix not in {".rs", ".js", ".html", ".css"}:
                continue
            if path.name == "test_renderer.js" or path.name == "check.js" or path.name.endswith("_check.js"):
                continue
            text = path.read_text(encoding="utf8")
            code = production_rust(text) if path.suffix == ".rs" else text
            for line in code.splitlines():
                if re.search(r"""['"]unsafe-inline['"]""", line):
                    self.fail(f"{path.relative_to(ROOT)}: new unsafe-inline")
            if path == SOURCE / "main.rs":
                mask = rust_mask(code)
                start = re.search(r"\bfn\s+build_html\s*\(", mask)
                self.assertIsNotNone(start, "build_html missing")
                body = mask[start.end():item_end(mask, start.end())]
                self.assertNotRegex(body, r"\bsplit_once\s*\(", "CSP HTML splitting returned")
