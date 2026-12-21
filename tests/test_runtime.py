import tempfile
import unittest
from pathlib import Path
from eminhub.runtime import policy, protocol
from eminhub.runtime.rollout import Rollout


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_wire(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "thread/start", "params": {}}
        self.assertEqual(protocol.decode(protocol.encode(request)), request)
        for data in ("{}", "[]", '{"jsonrpc":"2.0","method":"unknown"}'):
            with self.assertRaises(ValueError):
                protocol.decode(data)

    def test_policy(self):
        for name in ("../out", ".git/a", ".ENV", "x/Memory/a", ".agents/a", ".codex/a", ".aws/a"):
            with self.assertRaises(ValueError):
                policy.write_path(self.root, name, "workspace-write")
        with self.assertRaises(ValueError):
            policy.write_path(self.root, "ok.py")
        self.assertEqual(policy.write_path(self.root, "ok.py", "workspace-write"), self.root.resolve() / "ok.py")
        self.assertFalse(policy.allowed(["python", "-c", "print(1)"]))
        self.assertTrue(policy.allowed(["git", "status"]))

    def test_link(self):
        link = self.root / "link"
        try:
            link.symlink_to(self.root.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink creation unavailable")
        with self.assertRaises(ValueError):
            policy.write_path(self.root, "link/out", "workspace-write")

    def test_history(self):
        log = Rollout(self.root)
        key = log.start()
        log.append(key, {"turnId": "a", "output": "data:image/png;base64,YWJj"})
        log.append(key, {"turnId": "a", "output": "ğ" * 70000})
        log.append(key, {"turnId": "b", "output": "later"})
        self.assertEqual(log.threads(), [key])
        rows = log.resume(key)
        self.assertIn("sha256", str(rows[0]))
        self.assertNotIn("YWJj", str(rows))
        self.assertIn("[TRUNCATED]", rows[1]["output"])
        self.assertEqual(log.resume(log.fork(key, "a")), rows[:2])
        self.assertLessEqual(max(map(len, (self.root / (key + ".jsonl")).read_bytes().splitlines())), 65536)
        with self.assertRaises(ValueError):
            log.resume("../other")
