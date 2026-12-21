from pathlib import Path
import tempfile
import unittest
import sqlite3
from contextlib import closing
from unittest.mock import patch

from eminhub.semantic import SemanticIndex
from eminhub.workspace import Workspace


class FakeEmbedder:
    def __init__(self):
        self.calls = 0

    def embed(self, model, texts):
        self.calls += 1
        return [[float("python" in item.lower()), float("garden" in item.lower()), 0.1]
                for item in texts]

    def model_digest(self, model):
        return "a" * 64


class SemanticTests(unittest.TestCase):
    def test_concurrent_update_survives_older_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            guide = root / "guide.md"
            guide.write_text("old")
            database = Path(folder) / "index.sqlite3"
            first = SemanticIndex(Workspace(root), database, FakeEmbedder(), "embedding")
            second = SemanticIndex(Workspace(root), database, FakeEmbedder(), "embedding")

            def concurrent_update(event):
                if event["status"] == "embedding":
                    guide.write_text("Python")
                    (root / "added.md").write_text("garden")
                    self.assertEqual(second.build()["updated_files"], 2)

            report = first.build(progress=concurrent_update)
            self.assertEqual(report["skipped_files"], 1)
            self.assertEqual(report["removed_files"], 0)
            self.assertEqual(first.status()["indexed_files"], 2)
            self.assertEqual(first.query("Python", 1)[0]["text"], "Python")

    def test_disappearing_source_does_not_interrupt_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            guide = root / "a.md"
            guide.write_text("old")
            (root / "b.md").write_text("garden")
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", FakeEmbedder(), "embedding")

            def change(event):
                if event["status"] == "embedding" and event["path"] == "a.md":
                    guide.rename(root / "moved.md")

            report = index.build(progress=change)
            self.assertEqual(report["skipped_files"], 1)
            self.assertEqual(report["updated_files"], 1)
            self.assertEqual(index.query("garden")[0]["path"], "b.md")

    def test_query_reconstructs_source_and_rejects_invalid_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.md").write_bytes(b" " * 1099 + b"\nPython setup")
            database = Path(folder) / "index.sqlite3"
            index = SemanticIndex(Workspace(root), database, FakeEmbedder(), "embedding")
            index.build()
            with closing(sqlite3.connect(database)) as db:
                with db:
                    db.execute("UPDATE chunks SET content='wrong excerpt', line=999")
                result = index.query("Python", 2)
                self.assertEqual(result[0]["line"], 2)
                self.assertEqual(result[0]["text"], "Python setup")
                with db:
                    db.execute("UPDATE chunks SET vector='[true,0,1]' WHERE ordinal=0")
                with self.assertRaisesRegex(ValueError, "embedding value"):
                    index.query("Python", 1)
                with db:
                    db.execute("UPDATE chunks SET vector='[1,0,0]', ordinal=99 WHERE ordinal=0")
                with self.assertRaisesRegex(ValueError, "chunk missing"):
                    index.query("Python", 2)

    def test_status_excludes_private_paths_before_read(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.md").write_bytes(b"Python")
            database = Path(folder) / "index.sqlite3"
            workspace = Workspace(root)
            index = SemanticIndex(workspace, database, FakeEmbedder(), "embedding")
            index.build()
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("UPDATE chunks SET path='memory/private.md'")
            with patch.object(workspace, "read", wraps=workspace.read) as read:
                self.assertEqual(index.status()["stale_files"], 1)
                self.assertEqual(index.query("Python"), [])
                read.assert_not_called()

    def test_rebuild_publishes_only_complete_new_index(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("Python guide", encoding="utf-8")
            workspace = Workspace(root)
            provider = FakeEmbedder()
            target = Path(folder) / "new.sqlite3"
            with self.assertRaisesRegex(ValueError, "incomplete"):
                SemanticIndex.rebuild_to(workspace, target, provider, "embed", cancelled=lambda: True)
            self.assertFalse(target.exists())
            result = SemanticIndex.rebuild_to(workspace, target, provider, "embed")
            self.assertTrue(result["complete"])
            before = target.read_bytes()
            with self.assertRaises(FileExistsError):
                SemanticIndex.rebuild_to(workspace, target, provider, "embed")
            self.assertEqual(target.read_bytes(), before)
            self.assertEqual(list(Path(folder).glob("eminhub-index-*")), [])

    def test_changed_model_or_dimensions_never_mix_vectors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("Python guide", encoding="utf-8")
            provider = FakeEmbedder()
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", provider, "embed")
            index.build()
            with patch.object(provider, "model_digest", return_value="b" * 64):
                with self.assertRaisesRegex(ValueError, "model changed"):
                    index.query("Python")
                with self.assertRaisesRegex(ValueError, "model changed"):
                    index.build()
            with patch.object(provider, "embed", return_value=[[1.0, 2.0]]):
                with self.assertRaisesRegex(ValueError, "dimensions differ"):
                    index.query("Python")
            self.assertEqual(index.status()["chunks"], 1)

    def test_rejects_legacy_index_without_guessing_model_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("Python guide", encoding="utf-8")
            database = Path(folder) / "index.sqlite3"
            index = SemanticIndex(Workspace(root), database, FakeEmbedder(), "embed")
            index.build()
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("DELETE FROM metadata WHERE key = 'model_digest'")
            with self.assertRaisesRegex(ValueError, "unverified"):
                index.query("Python")
            with self.assertRaisesRegex(ValueError, "unverified"):
                index.build()
            self.assertEqual(index.status()["chunks"], 1)

    def test_model_change_during_embedding_does_not_commit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("Python guide", encoding="utf-8")
            provider = FakeEmbedder()
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", provider, "embed")
            with patch.object(provider, "model_digest", side_effect=["a" * 64, "b" * 64]):
                with self.assertRaisesRegex(ValueError, "changed during indexing"):
                    index.build()
            self.assertEqual(index.status()["chunks"], 0)

    def test_rejects_index_with_unexpected_trigger(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            database = Path(folder) / "index.sqlite3"
            workspace = Workspace(root)
            SemanticIndex(workspace, database, FakeEmbedder(), "embed")
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TRIGGER unexpected AFTER INSERT ON chunks BEGIN SELECT 1; END")
            before = database.read_bytes()
            for create in (True, False):
                with self.assertRaises(ValueError):
                    SemanticIndex(workspace, database, FakeEmbedder(), "embed", create=create)
            self.assertEqual(database.read_bytes(), before)

    def test_build_does_not_generate_chunks_past_document_limit(self):
        def bounded_chunks(content):
            for i in range(100):
                yield i + 1, "text"
            raise AssertionError("Generated beyond the chunk limit")

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "doc.txt").write_text("text", encoding="utf-8")
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", FakeEmbedder(), "embed")
            with patch("eminhub.semantic.chunks", bounded_chunks):
                self.assertEqual(index.build()["chunks"], 100)

    def test_cancel_during_last_embedding_does_not_commit_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("guide", encoding="utf-8")
            stopped = []
            class Embedder(FakeEmbedder):
                def embed(self, model, texts):
                    stopped.append(True)
                    return super().embed(model, texts)
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", Embedder(), "embedding")
            report = index.build(cancelled=lambda: bool(stopped))
            self.assertTrue(report["cancelled"])
            self.assertEqual(index.status()["chunks"], 0)

    def test_cancelled_build_does_not_store_partial_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("x" * 3000, encoding="utf-8")
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", FakeEmbedder(), "embedding")
            stop = []
            report = index.build(progress=lambda event: stop.append(True), cancelled=lambda: bool(stop))
            self.assertTrue(report["cancelled"])
            self.assertFalse(report["complete"])
            self.assertEqual(index.status()["chunks"], 0)
            self.assertEqual(index.build()["updated_files"], 1)

    def test_rejects_unrelated_database_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            database = Path(folder) / "other.sqlite3"
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TABLE important (value TEXT)")
            with self.assertRaises(ValueError):
                SemanticIndex(Workspace(root), database, FakeEmbedder(), "embedding")
            with closing(sqlite3.connect(database)) as db:
                tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            self.assertEqual(tables, ["important"])

    def test_read_only_open_never_creates_or_builds_index(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            database = Path(folder) / "index.sqlite3"
            workspace = Workspace(root)
            with self.assertRaises(ValueError):
                SemanticIndex(workspace, database, FakeEmbedder(), "embedding", create=False)
            self.assertFalse(database.exists())
            SemanticIndex(workspace, database, FakeEmbedder(), "embedding")
            reader = SemanticIndex(workspace, database, FakeEmbedder(), "embedding", create=False)
            self.assertEqual(reader.status()["chunks"], 0)
            with self.assertRaises(PermissionError):
                reader.build()

    def test_build_incremental_query_and_stale_results(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            first = root / "guide.txt"
            first.write_text("Python setup and installation", encoding="utf-8")
            (root / "plants.txt").write_text("Garden watering", encoding="utf-8")
            provider = FakeEmbedder()
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", provider, "embedding")
            events = []
            self.assertEqual(index.build(events.append)["updated_files"], 2)
            self.assertEqual([event["status"] for event in events].count("indexed"), 2)
            count = provider.calls
            self.assertEqual(index.build()["updated_files"], 0)
            self.assertEqual(provider.calls, count)
            self.assertEqual(index.status(), {"indexed_files": 2, "chunks": 2, "stale_files": 0})
            self.assertEqual(provider.calls, count)
            self.assertEqual(index.query("Python", 1)[0]["path"], "guide.txt")
            first.write_text("Changed content", encoding="utf-8")
            self.assertEqual(index.status()["stale_files"], 1)
            self.assertNotIn("guide.txt", [item["path"] for item in index.query("Python")])
            self.assertEqual(index.build()["updated_files"], 1)
            (root / "plants.txt").unlink()
            self.assertEqual(index.status()["stale_files"], 1)
            self.assertEqual(index.build()["removed_files"], 1)
            self.assertEqual(index.status()["stale_files"], 0)
            with self.assertRaises(ValueError):
                SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3", provider, "other-model")

    def test_database_inside_workspace_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                SemanticIndex(Workspace(folder), Path(folder) / "index.sqlite3", FakeEmbedder(), "embedding")

    def test_build_reports_truncated_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "long.txt").write_text("x" * 110101, encoding="utf-8")
            index = SemanticIndex(Workspace(root), Path(folder) / "index.sqlite3",
                                  FakeEmbedder(), "embedding")
            report = index.build()
            self.assertEqual(report["truncated_files"], 1)
            self.assertEqual(report["chunks"], 100)
            self.assertEqual(index.build()["truncated_files"], 1)
            (root / "long.txt").write_text(" " * 120000 + "end", encoding="utf-8")
            self.assertEqual(index.build()["truncated_files"], 0)
