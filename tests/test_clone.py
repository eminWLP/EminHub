import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from eminhub import clone
from eminhub.workspace import Workspace
from eminhub.batch import apply_batch

REPO = Path(__file__).resolve().parents[1]

class CloneTests(unittest.TestCase):
    def fixture(self, base):
        root = base / "root"
        root.mkdir()
        for name, data in clone.files(REPO, public_only=True).items():
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        clone.initialize_memory(root, True)
        return root

    def test_contract_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = self.fixture(base)
            self.assertTrue(clone.audit(root)["ok"])
            archive = base / "clone.zip"
            with self.assertRaises(PermissionError):
                clone.export(root, archive)
            clone.export(root, archive, True)
            dest = base / "restored"
            clone.restore(archive, dest, True)
            self.assertEqual(clone.files(root, public_only=True), clone.files(dest))
            with self.assertRaises(FileExistsError):
                clone.restore(archive, dest, True)

    def test_traversal_and_secrets_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            bad = base / "bad.zip"
            with zipfile.ZipFile(bad, "w") as archive:
                archive.writestr("../escape", "bad")
                archive.writestr("manifest.json", "{}")
            with self.assertRaises(ValueError):
                clone.restore(bad, base / "dest", True)
            root = self.fixture(base)
            (root / "memory/preferences.md").write_text("password=example123456", encoding="utf-8")
            self.assertFalse(clone.audit(root)["ok"])
            clone.export(root, base / "public.zip", True)
            (root / "AGENTS.md").write_text("password=example123456", encoding="utf-8")
            with self.assertRaises(ValueError):
                clone.export(root, base / "no.zip", True)

    def test_memory_requires_review_and_checks_staleness(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.fixture(Path(temp))
            proposals = clone.memory_proposal(root, "workflow", "Use tests", "Reliability", "Run suite")
            self.assertFalse((root / "memory/workflow.md").exists())
            (root / "memory/index.md").write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):
                apply_batch(Workspace(root), proposals, approved=True)
            self.assertFalse((root / "memory/workflow.md").exists())

    def test_invalid_paths(self):
        for path in ("../a", "/a", "memory/../a.md", "skills/.hidden/SKILL.md", "C:/a", "memory\\a.md"):
            self.assertFalse(clone.allowed(path), path)

    def test_context_selects_only_requested_topics_and_skills(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.fixture(Path(temp))
            pack = clone.context_pack(root, ["identity"], ["development"])
            paths = [item["path"] for item in pack["files"]]
            self.assertIn("memory/identity.md", paths)
            self.assertIn("skills/development/SKILL.md", paths)
            self.assertNotIn("memory/preferences.md", paths)
            with self.assertRaises(ValueError):
                clone.context_pack(root, ["../private"])

    def test_updated_topic_updates_index_without_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.fixture(Path(temp))
            clone.memory_proposal(root, "identity", "New rule", "Reason", "Apply", approved=True)
            index = (root / "memory/index.md").read_text(encoding="utf-8")
            self.assertEqual(index.count("(identity.md)"), 1)
            self.assertNotIn("New rule", index)
            self.assertIn("New rule", (root / "memory/identity.md").read_text(encoding="utf-8"))

    def test_sync_preview_checks_outgoing_history(self):
        import shutil
        import subprocess
        if not shutil.which("git"):
            self.skipTest("Git unavailable")
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            remote, root = base / "remote.git", base / "repo"
            def git(*args):
                return subprocess.run(["git", *map(str, args)], check=True, capture_output=True)
            git("init", "--bare", remote)
            git("init", root)
            git("-C", root, "config", "user.name", "Test")
            git("-C", root, "config", "user.email", "test@example.invalid")
            (root / "readme.md").write_text("initial", encoding="utf-8")
            git("-C", root, "add", ".")
            git("-C", root, "commit", "-m", "initial")
            git("-C", root, "remote", "add", "origin", remote)
            branch = git("-C", root, "symbolic-ref", "--short", "HEAD").stdout.decode().strip()
            git("-C", root, "config", "branch." + branch + ".remote", "origin")
            git("-C", root, "config", "branch." + branch + ".merge", "refs/heads/main")
            git("-C", root, "update-ref", "refs/remotes/origin/main", "HEAD")
            (root / "notes.txt").write_text("password=example123456", encoding="utf-8")
            git("-C", root, "add", ".")
            git("-C", root, "commit", "-m", "test")
            report = clone.sync_preview(root)
            self.assertTrue(report["issues"])
            with self.assertRaises(PermissionError):
                clone.sync_push(root, report["head"])
            with self.assertRaises(ValueError):
                clone.sync_push(root, report["head"], approved=True)

    def test_sync_binds_destination_and_requires_upstream(self):
        import shutil
        import subprocess
        if not shutil.which("git"):
            self.skipTest("Git unavailable")
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root, remote = base / "repo", base / "remote.git"
            def git(*args):
                result = subprocess.run(["git", *map(str, args)], capture_output=True)
                if result.returncode:
                    self.fail(result.stderr.decode("utf-8", "replace"))
                return result
            git("init", "--bare", remote)
            git("init", root)
            git("-C", root, "config", "user.name", "Test")
            git("-C", root, "config", "user.email", "test@example.invalid")
            (root / "readme.md").write_text("first", encoding="utf-8")
            git("-C", root, "add", ".")
            git("-C", root, "commit", "-m", "first")
            self.assertIsNone(clone.sync_preview(root)["upstream"])
            git("-C", root, "remote", "add", "origin", remote)
            branch = git("-C", root, "symbolic-ref", "--short", "HEAD").stdout.decode().strip()
            git("-C", root, "config", "branch." + branch + ".remote", "origin")
            git("-C", root, "config", "branch." + branch + ".merge", "refs/heads/" + branch)
            git("-C", root, "update-ref", "refs/remotes/origin/" + branch, "HEAD")
            (root / "readme.md").write_text("second", encoding="utf-8")
            git("-C", root, "commit", "-am", "second")
            report = clone.sync_preview(root)
            git("-C", root, "remote", "set-url", "--push", "origin", base / "other.git")
            with self.assertRaises(ValueError):
                clone.sync_push(root, report["head"], True, report["destination_sha256"])
            git("-C", root, "remote", "set-url", "--push", "origin", remote)
            from unittest.mock import patch
            run = subprocess.run
            pushes = []
            def intercept(args, **kwargs):
                if "push" in args:
                    pushes.append(args)
                    return subprocess.CompletedProcess(args, 0, "", "")
                return run(args, **kwargs)
            with patch("eminhub.clone.subprocess.run", side_effect=intercept):
                clone.sync_push(root, report["head"], True, report["destination_sha256"])
            self.assertEqual(len(pushes), 1)
            self.assertIn("--force-with-lease=" + report["destination"] + ":" + report["upstream_head"], pushes[0])

    def test_repetition_is_local_and_opt_in(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.fixture(Path(temp))
            self.assertFalse(clone.record_repetition(root, "audit")["saved"])
            self.assertFalse((root / "workspaces/.repetitions.json").exists())
            for _ in range(3):
                result = clone.record_repetition(root, "audit", True)
            self.assertTrue(result["suggest_script"])
            self.assertEqual(result["count"], 3)
