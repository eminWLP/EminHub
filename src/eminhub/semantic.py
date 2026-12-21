"""Optional local semantic index backed by SQLite and Ollama embeddings."""
from contextlib import closing
from itertools import islice
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from .knowledge import EXTENSIONS, EXCLUDED, shared_path

MAX_FILES = 50
MAX_CHUNKS = 1000


def validate_index_schema(db, *, allow_empty=False):
    """Reject unrelated tables, views and triggers before accessing an index."""
    objects = set(db.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
    if not objects and allow_empty:
        return False
    if objects != {("table", "metadata"), ("table", "chunks")}:
        raise ValueError("Database is not an EminHub index")
    expected = {
        "metadata": [("key", "TEXT", 1), ("value", "TEXT", 0)],
        "chunks": [("path", "TEXT", 1), ("ordinal", "INTEGER", 2), ("line", "INTEGER", 0),
                   ("digest", "TEXT", 0), ("content", "TEXT", 0), ("vector", "TEXT", 0)],
    }
    for table, shape in expected.items():
        columns = [(row[1], row[2].upper(), row[5]) for row in db.execute("PRAGMA table_info(" + table + ")")]
        if columns != shape:
            raise ValueError("Invalid index schema")
    return True


def _windows(content):
    line = 1
    for start in range(0, len(content), 1100):
        part = content[start:start + 1200]
        if part.strip():
            yield line, part, start + len(part)
        line += part.count("\n", 0, 1100)


def chunks(content):
    for line, part, _ in _windows(content):
        yield line, part


def cosine(left, right):
    if len(left) != len(right):
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    return numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0


def vector_width(vectors):
    width = None
    if not vectors:
        raise ValueError("Empty embedding response")
    for vector in vectors:
        if not isinstance(vector, list) or not 1 <= len(vector) <= 4096:
            raise ValueError("Invalid embedding vector")
        if width is not None and len(vector) != width:
            raise ValueError("Embedding dimensions differ")
        width = len(vector)
        if any(type(value) not in (int, float) or not -1e6 <= value <= 1e6 for value in vector):
            raise ValueError("Invalid embedding value")
    return width


class SemanticIndex:
    @classmethod
    def rebuild_to(cls, workspace, database, provider, model, *, progress=None, cancelled=None):
        """Publish a complete new index without replacing an existing database."""
        target = Path(database).expanduser().resolve()
        if target.is_relative_to(workspace.root):
            raise ValueError("Store the index outside the selected workspace")
        if target.exists():
            raise FileExistsError(target)
        fd, name = tempfile.mkstemp(prefix="eminhub-index-", suffix=".sqlite", dir=target.parent)
        os.close(fd)
        staging = Path(name)
        try:
            index = cls(workspace, staging, provider, model)
            result = index.build(progress=progress, cancelled=cancelled)
            if not result["complete"] or result["skipped_files"] or result["truncated_files"]:
                raise ValueError("Index rebuild incomplete; destination was not published")
            if index.status()["stale_files"]:
                raise ValueError("Sources changed during rebuild")
            # Windows rename refuses an existing destination. POSIX rename may replace it.
            if os.name == "nt":
                os.rename(staging, target)
            else:
                os.link(staging, target)
            return result
        finally:
            staging.unlink(missing_ok=True)

    def __init__(self, workspace, database, provider, model, *, create=True):
        self.workspace = workspace
        self.database = Path(database).expanduser().resolve()
        if self.database.is_relative_to(workspace.root):
            raise ValueError("Store the index outside the selected workspace")
        if not model:
            raise ValueError("Select an embedding model")
        if not create and not self.database.is_file():
            raise ValueError("Index not found; build it first")
        self.provider = provider
        self.model = model
        self.create = create
        if not create:
            with closing(self._connect()) as db:
                try:
                    validate_index_schema(db)
                    binding = dict(db.execute("SELECT key, value FROM metadata"))
                    db.execute("SELECT path, ordinal, line, digest, content, vector FROM chunks LIMIT 0")
                except sqlite3.DatabaseError as exc:
                    raise ValueError("Invalid index database") from exc
                if binding.get("root") != str(workspace.root) or binding.get("model") != model:
                    raise ValueError("Index belongs to a different workspace or model")
            return
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if validate_index_schema(db, allow_empty=True):
                binding = dict(db.execute("SELECT key, value FROM metadata"))
                if binding.get("root") != str(workspace.root) or binding.get("model") != model:
                    raise ValueError("Index belongs to a different workspace or model")
            db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS chunks (path TEXT NOT NULL, ordinal INTEGER NOT NULL, "
                       "line INTEGER NOT NULL, digest TEXT NOT NULL, content TEXT NOT NULL, "
                       "vector TEXT NOT NULL, PRIMARY KEY(path, ordinal))")
            binding = {"root": str(workspace.root), "model": model}
            for key, value in binding.items():
                previous = db.execute("SELECT value FROM metadata WHERE key = ?", (key,)).fetchone()
                if previous and previous[0] != value:
                    raise ValueError("Index belongs to a different workspace or model")
                db.execute("INSERT OR IGNORE INTO metadata(key,value) VALUES (?,?)", (key, value))

    def _connect(self):
        if not self.create:
            return sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True, timeout=10)
        return sqlite3.connect(self.database, timeout=10)

    def _model_digest(self):
        value = self.provider.model_digest(self.model)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("Invalid embedding model digest")
        return value

    @staticmethod
    def _check_digest(db, expected):
        row = db.execute("SELECT value FROM metadata WHERE key = 'model_digest'").fetchone()
        if row is None or row[0] != expected:
            raise ValueError("Embedding model changed or is unverified; build a new index at a different path")

    def _bind_digest(self, expected):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT value FROM metadata WHERE key = 'model_digest'").fetchone()
            if row is not None and row[0] == expected:
                return
            if db.execute("SELECT 1 FROM chunks LIMIT 1").fetchone():
                self._check_digest(db, expected)
            db.execute("DELETE FROM metadata WHERE key = 'dimensions'")
            db.execute("INSERT OR REPLACE INTO metadata(key, value) VALUES ('model_digest', ?)", (expected,))

    def status(self):
        """Report indexed files and stale entries without an embedding request."""
        with closing(self._connect()) as db:
            rows = db.execute("SELECT path, digest, COUNT(*) FROM chunks GROUP BY path, digest").fetchall()
        stale = 0
        for path, expected, _ in rows:
            try:
                shared_path(self.workspace, path)
                content = self.workspace.read(path)
                if hashlib.sha256(content.encode("utf-8")).hexdigest() != expected:
                    stale += 1
            except (OSError, ValueError, UnicodeError):
                stale += 1
        return {"indexed_files": len({path for path, _, _ in rows}),
                "chunks": sum(count for _, _, count in rows), "stale_files": stale}

    def _paths(self):
        visited = 0
        self._scan_complete = True
        def scan_error(error):
            self._scan_complete = False

        for base, dirs, names in os.walk(self.workspace.root, followlinks=False, onerror=scan_error):
            relative_base = Path(base).relative_to(self.workspace.root)
            allowed = []
            for name in sorted(dirs):
                if name.startswith(".") or name.lower() in EXCLUDED:
                    continue
                try:
                    shared_path(self.workspace, str(relative_base / name))
                    allowed.append(name)
                except OSError:
                    self._scan_complete = False
                    continue
                except ValueError:
                    continue
            dirs[:] = allowed
            for name in sorted(names):
                visited += 1
                if visited > 10000:
                    self._scan_complete = False
                    return
                if name.startswith(".") or Path(name).suffix.lower() not in EXTENSIONS:
                    continue
                relative = str(relative_base / name)
                try:
                    shared_path(self.workspace, relative)
                except OSError:
                    self._scan_complete = False
                    continue
                except ValueError:
                    continue
                yield relative

    def _source_matches(self, path, digest):
        try:
            shared_path(self.workspace, path)
            current = self.workspace.read_bytes(path)
        except (OSError, ValueError):
            return False
        return current is not None and hashlib.sha256(current).hexdigest() == digest

    def _prune_missing(self, db):
        """Remove entries whose source is confirmed missing; retain unreadable paths."""
        removed = 0
        stored_paths = dict(db.execute("SELECT path, digest FROM chunks GROUP BY path"))
        for stored_path, original in stored_paths.items():
            try:
                self.workspace.path(stored_path).stat()
            except FileNotFoundError:
                with db:
                    deleted = db.execute("DELETE FROM chunks WHERE path = ? AND digest = ?",
                                         (stored_path, original))
                    removed += int(deleted.rowcount > 0)
            except (OSError, ValueError):
                continue
        return stored_paths, removed

    def _embed_pieces(self, pieces, cancelled):
        vectors = []
        for start in range(0, len(pieces), 8):
            if cancelled and cancelled():
                return None
            vectors.extend(self.provider.embed(self.model, [piece for _, piece in pieces[start:start + 8]]))
        if cancelled and cancelled():
            return None
        if len(vectors) != len(pieces):
            raise ValueError("Embedding count changed")
        return vectors

    def _write_file_chunks(self, db, path, digest, pieces, vectors, model_digest):
        dimensions = vector_width(vectors)
        if self._model_digest() != model_digest:
            raise ValueError("Embedding model changed during indexing")
        with db:
            db.execute("BEGIN IMMEDIATE")
            self._check_digest(db, model_digest)
            # Check the final source and capacity after acquiring the writer lock.
            if not self._source_matches(path, digest):
                return False
            others = db.execute("SELECT COUNT(*) FROM chunks WHERE path <> ?", (path,)).fetchone()[0]
            if others + len(pieces) > MAX_CHUNKS:
                raise ValueError(f"Index exceeds {MAX_CHUNKS} chunks; use a smaller workspace")
            width = db.execute("SELECT value FROM metadata WHERE key = 'dimensions'").fetchone()
            if width and width[0] != str(dimensions):
                raise ValueError("Embedding dimensions differ from the index")
            db.execute("INSERT OR IGNORE INTO metadata(key, value) VALUES ('dimensions', ?)",
                       (str(dimensions),))
            db.execute("DELETE FROM chunks WHERE path = ?", (path,))
            db.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?)", (
                (path, ordinal, line, digest, piece, json.dumps(vector))
                for ordinal, ((line, piece), vector) in enumerate(zip(pieces, vectors))
            ))
        return True

    def _prune_unseen(self, db, stored_paths, seen):
        removed = 0
        complete = True
        with db:
            for path in set(stored_paths) - seen:
                try:
                    shared_path(self.workspace, path).stat()
                    continue
                except (FileNotFoundError, ValueError):
                    pass
                except OSError:
                    complete = False
                    continue
                deleted = db.execute("DELETE FROM chunks WHERE path = ? AND digest = ?",
                                     (path, stored_paths[path]))
                removed += int(deleted.rowcount > 0)
        return removed, complete

    def build(self, progress=None, cancelled=None):
        if not self.create:
            raise PermissionError("Open the index for building first")
        if cancelled and cancelled():
            return {"updated_files": 0, "scanned_files": 0, "skipped_files": 0,
                    "truncated_files": 0, "removed_files": 0, "chunks": self.status()["chunks"],
                    "complete": False, "cancelled": True}
        model_digest = self._model_digest()
        self._bind_digest(model_digest)
        updated = scanned = skipped = truncated = 0
        seen, complete, stopped = set(), True, False
        with closing(self._connect()) as db:
            stored_paths, removed = self._prune_missing(db)
            for path in self._paths():
                if cancelled and cancelled():
                    complete, stopped = False, True
                    break
                scanned += 1
                seen.add(path)
                try:
                    content = self.workspace.read(path)
                except (OSError, ValueError, UnicodeError):
                    skipped += 1
                    continue
                digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
                previous = db.execute("SELECT digest FROM chunks WHERE path = ? LIMIT 1", (path,)).fetchone()
                if len(content) > 110100:
                    last = next(islice(_windows(content), 99, 100), None)
                    if last and content[last[2]:].strip():
                        truncated += 1
                if previous and previous[0] == digest:
                    continue
                pieces = list(islice(chunks(content), 100))
                if updated >= MAX_FILES:
                    complete = False
                    break
                if not pieces:
                    if previous:
                        with db:
                            db.execute("BEGIN IMMEDIATE")
                            if not self._source_matches(path, digest):
                                skipped += 1
                                continue
                            deleted = db.execute("DELETE FROM chunks WHERE path = ? AND digest = ?",
                                                 (path, previous[0]))
                            updated += int(deleted.rowcount > 0)
                    continue
                if progress:
                    progress({"path": path, "chunks": len(pieces), "status": "embedding"})
                vectors = self._embed_pieces(pieces, cancelled)
                if vectors is None:
                    complete, stopped = False, True
                    break
                if not self._write_file_chunks(db, path, digest, pieces, vectors, model_digest):
                    skipped += 1
                    continue
                updated += 1
                if progress:
                    progress({"path": path, "chunks": len(pieces), "status": "indexed"})
            complete = complete and self._scan_complete
            if complete:
                # Never remove an entry that wasn't in our starting snapshot.
                extra_removed, complete = self._prune_unseen(db, stored_paths, seen)
                removed += extra_removed
            count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        if count > MAX_CHUNKS:
            raise ValueError("Index exceeds 1000 chunks; use a smaller workspace")
        return {"updated_files": updated, "scanned_files": scanned,
                "skipped_files": skipped, "truncated_files": truncated,
                "removed_files": removed, "chunks": count, "complete": complete, "cancelled": stopped}

    def query(self, text, limit=5, *, distinct_paths=False):
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise ValueError("Query must contain 1 to 4000 characters")
        limit = max(1, min(int(limit), 20))
        model_digest = self._model_digest()
        with closing(self._connect()) as db:
            self._check_digest(db, model_digest)
        vectors = self.provider.embed(self.model, [text])
        if len(vectors) != 1:
            raise ValueError("Invalid embedding response")
        dimensions = vector_width(vectors)
        vector = vectors[0]
        if self._model_digest() != model_digest:
            raise ValueError("Embedding model changed during search")
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            self._check_digest(db, model_digest)
            width = db.execute("SELECT value FROM metadata WHERE key = 'dimensions'").fetchone()
            # Keep a compact ranking and reconstruct excerpts from verified sources.
            # Loading every JSON vector together can retain millions of Python floats.
            scored = []
            rows = db.execute("SELECT path, ordinal, digest, vector FROM chunks LIMIT ?",
                              (MAX_CHUNKS + 1,))
            for path, ordinal, digest, encoded in rows:
                if len(scored) >= MAX_CHUNKS:
                    raise ValueError("Index exceeds search limit")
                if (not isinstance(path, str) or not 1 <= len(path) <= 4096
                        or type(ordinal) is not int or not 0 <= ordinal < 100
                        or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                        or not isinstance(encoded, str) or len(encoded) > 262144):
                    raise ValueError("Invalid semantic index row")
                try:
                    stored = json.loads(encoded)
                except RecursionError as exc:
                    raise ValueError("Invalid embedding vector") from exc
                if width is None or width[0] != str(dimensions) or vector_width([stored]) != dimensions:
                    raise ValueError("Embedding dimensions differ from the index")
                scored.append((cosine(vector, stored), path, ordinal, digest))
        scored.sort(reverse=True)
        results = []
        checked = {}
        seen = set()
        for score, path, ordinal, digest in scored:
            if distinct_paths and path in seen:
                continue
            if path not in checked:
                try:
                    shared_path(self.workspace, path)
                    current = self.workspace.read(path)
                    actual = hashlib.sha256(current.encode("utf-8")).hexdigest()
                    checked[path] = ((actual, list(islice(chunks(current), 100)))
                                     if actual == digest else None)
                except (OSError, ValueError, UnicodeError):
                    checked[path] = None
            if checked[path] is not None and checked[path][0] == digest:
                pieces = checked[path][1]
                if ordinal >= len(pieces):
                    raise ValueError("Indexed chunk missing from source")
                line, content = pieces[ordinal]
                results.append({"path": path, "line": line, "score": round(score, 4), "text": content})
                seen.add(path)
                if len(results) >= limit:
                    break
        return results
