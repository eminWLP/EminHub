import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import kontrol


class ControlTests(unittest.TestCase):
    def test_clean_checkout_and_private_index_without_reading_it(self):
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            base = Path(folder)
            (base / "hafiza").mkdir()
            (base / "hafiza/kararlar-sablon.md").write_text("template")
            (base / "AGENTS.md").write_text("map")
            for name in kontrol.SKILLS:
                topic = base / "skills" / name
                topic.mkdir(parents=True)
                (topic / "SKILL.md").write_text("name: " + name)
            kontrol.contract(base)
            local = base / "hafiza/dizin.md"
            local.write_bytes(b"\xff")
            with patch.object(kontrol, "document", wraps=kontrol.document) as documents:
                kontrol.contract(base)
                self.assertNotIn("hafiza/dizin.md", [c.args[1] for c in documents.call_args_list])
            local.write_bytes(b"x" * 4097)
            with self.assertRaises(ValueError):
                kontrol.contract(base)

    def test_fixture_exceptions_do_not_hide_extra_matches(self):
        marker = b"gh" + b"p_" + b"x" * 36
        for path in kontrol.FIXTURES:
            data = (kontrol.ROOT / path).read_bytes()
            self.assertFalse(kontrol.leak(path, data))
            self.assertTrue(kontrol.leak(path, data + b"\n" + marker))
            self.assertTrue(kontrol.leak(path, marker))

    def test_handoff_contract(self):
        recipe = kontrol.document(kontrol.ROOT, "skills/kota-ve-model-yonlendirme/SKILL.md", 4096, 64)
        prompt = recipe.split("**Devir metni**")[1].split("## Known errors")[0]
        for field in ("[klasör]", "[dal]@[HEAD]", "AGENTS.md", "hafiza/dizin.md",
                      "[yollar ve yeni dosyalar]", "[tamamlanan iş ve karar]",
                      "[son test ve sonucu]", "[sıradaki adım]", "[kabul ölçütü]"):
            self.assertIn(field, prompt)
        for tool in ("Antigravity", "Codex", "OpenCode"):
            self.assertIn(tool, recipe)

    def test_denied_paths_stop_before_content_access(self):
        for name in (b".env", b"nested/.env.local", b".ssh/id_ed25519", b"hafiza/karar.md"):
            entry = b"100644 " + b"0" * 40 + b" 0\t" + name + b"\0"
            with patch.object(kontrol, "git", return_value=entry) as git, \
                    patch.object(kontrol, "regular") as read:
                with self.assertRaises(ValueError):
                    kontrol.scan(Path("."))
                read.assert_not_called()
                self.assertEqual(git.call_count, 1)

    def test_oversized_map_blocks_tests(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            root = Path(folder)
            (root / "AGENTS.md").write_bytes(b"x" * 2049)
            with patch.object(kontrol, "tests") as tests:
                self.assertEqual(kontrol.main(root), 2)
                tests.assert_not_called()

    def test_staged_marker_is_blocked_without_echo(self):
        entry = b"100644 " + b"0" * 40 + b" 0\tfile.txt\0"
        marker = b"gh" + b"p_" + b"x" * 36
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()) as output:
            root = Path(folder)
            (root / "file.txt").write_bytes(b"clean")
            with patch.object(kontrol, "contract"), patch.object(
                    kontrol, "git", side_effect=[entry, b"40", marker]):
                self.assertEqual(kontrol.main(root), 2)
            self.assertNotIn(marker.decode(), output.getvalue())

    def test_failed_suite_returns_two(self):
        with patch.object(kontrol, "contract"), patch.object(kontrol, "scan"), \
                patch.object(kontrol.subprocess, "run") as run, redirect_stderr(io.StringIO()):
            run.return_value.returncode = 1
            run.return_value.stderr = b"Ran 1 test in 0.01s\nFAILED"
            with patch.dict(kontrol.os.environ, {"GIT_INDEX_FILE": "review", "GIT_DIR": "review"}):
                self.assertEqual(kontrol.main(), 2)
            env = run.call_args.kwargs["env"]
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("GIT_INDEX_FILE", env)
