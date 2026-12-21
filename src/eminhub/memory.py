"""Explicit local notes stored in SQLite."""
from pathlib import Path
from contextlib import closing, contextmanager
import hashlib
import json
import os
import sqlite3
import tempfile


class Memory:
    def __init__(self, database):
        self.database = Path(database).expanduser().resolve()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                objects = connection.execute(
                    "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
                ).fetchall()
                if objects and set(objects) not in ({("table", "notes")}, {("table", "notes"), ("table", "import_copies")}):
                    raise ValueError("Database is not an EminHub notes database")
                if objects:
                    columns = connection.execute("PRAGMA table_info(notes)").fetchall()
                    shape = [(c[1], c[2].upper(), c[3], c[5]) for c in columns]
                    if shape != [("id", "INTEGER", 0, 1), ("content", "TEXT", 1, 0),
                                 ("created_at", "TEXT", 1, 0)]:
                        raise ValueError("Database has an incompatible notes schema")
                else:
                    connection.execute(
                        "CREATE TABLE notes (id INTEGER PRIMARY KEY, content TEXT NOT NULL, "
                        "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
                    )
                if ("table", "import_copies") in objects:
                    columns = connection.execute("PRAGMA table_info(import_copies)").fetchall()
                    if [(c[1], c[2], c[5]) for c in columns] != [
                            ("backup", "TEXT", 1), ("source", "INTEGER", 2), ("target", "INTEGER", 0)]:
                        raise ValueError("Invalid import history")
        except sqlite3.DatabaseError as exc:
            raise ValueError("Invalid notes database") from exc

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.database, timeout=5)) as connection:
            from .retrieval import fold_text
            connection.create_function("casefold", 1, fold_text, deterministic=True)
            with connection:
                yield connection

    def add(self, content):
        content = content.strip()
        if not content or len(content) > 100_000:
            raise ValueError("Note must contain 1 to 100000 characters")
        with self._connect() as connection:
            cursor = connection.execute("INSERT INTO notes (content) VALUES (?)", (content,))
            return cursor.lastrowid

    def search(self, query="", limit=20):
        limit = max(1, min(int(limit), 100))
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT id, content, created_at FROM notes "
                "WHERE instr(casefold(content), casefold(?)) > 0 ORDER BY id DESC LIMIT ?",
                (query, limit),
            ).fetchall()
            return [dict(row) for row in rows]

    def remove(self, note_id):
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM notes WHERE id = ?", (int(note_id),))
            return cursor.rowcount == 1

    def get(self, note_id):
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute("SELECT id, content, created_at FROM notes WHERE id = ?",
                                     (int(note_id),)).fetchone()
            if row is None:
                raise ValueError("Note not found")
            return dict(row)

    def retrieve(self, query, limit=5):
        from .retrieval import rank_notes
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT id, substr(content, 1, 4000) AS content, created_at FROM notes ORDER BY id DESC LIMIT 1000"
            ).fetchall()
            ranked = rank_notes(query, [dict(row) for row in rows], limit)
            results = []
            for note in ranked:
                row = connection.execute(
                    "SELECT id, content, created_at FROM notes WHERE id = ?", (note["id"],)
                ).fetchone()
                if row:
                    results.append(dict(row))
            return results

    def export(self, path):
        destination = Path(path).expanduser().resolve()
        if destination == self.database or (destination.exists() and os.path.samefile(destination, self.database)):
            raise ValueError("Backup path must differ from the notes database")
        fd, temporary = tempfile.mkstemp(dir=destination.parent, prefix=".eminhub-notes-")
        count = 0
        try:
            with os.fdopen(fd, "wb") as stream, self._connect() as connection:
                connection.row_factory = sqlite3.Row
                stream.write(b'{"version":1,"notes":[')
                for row in connection.execute("SELECT id, content, created_at FROM notes ORDER BY id LIMIT 10001"):
                    if count >= 10000:
                        raise ValueError("Export exceeds 10000 notes")
                    raw = json.dumps(dict(row), ensure_ascii=False).encode("utf-8")
                    if stream.tell() + len(raw) + bool(count) + 2 > 4 * 1024 * 1024:
                        raise ValueError("Export exceeds 4 MiB")
                    if count:
                        stream.write(b",")
                    stream.write(raw)
                    count += 1
                stream.write(b"]}")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return count

    @staticmethod
    def read_import(path):
        with Path(path).open("rb") as stream:
            raw = stream.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("Import exceeds 4 MiB")
        data = json.loads(raw)
        if (not isinstance(data, dict) or set(data) != {"version", "notes"}
                or type(data["version"]) is not int or data["version"] != 1
                or not isinstance(data["notes"], list)
                or len(data["notes"]) > 10000):
            raise ValueError("Invalid note backup")
        for note in data["notes"]:
            if (not isinstance(note, dict) or set(note) != {"id", "content", "created_at"}
                    or type(note["id"]) is not int or not 1 <= note["id"] <= 2**63 - 1
                    or not isinstance(note["content"], str)
                    or not note["content"].strip() or len(note["content"]) > 100000
                    or not isinstance(note["created_at"], str)):
                raise ValueError("Invalid note backup entry")
        if len({note["id"] for note in data["notes"]}) != len(data["notes"]):
            raise ValueError("Duplicate note IDs in backup")
        return data["notes"]

    def preview_import(self, path, *, reviewed=False):
        notes = self.read_import(path)
        result = {"new": 0, "unchanged": 0, "conflicts": []}
        with self._connect() as connection:
            connection.execute("BEGIN")
            if reviewed:
                result["snapshot"] = self._import_snapshot(connection, notes)
            for note in notes:
                existing = connection.execute(
                    "SELECT content, created_at FROM notes WHERE id = ?", (note["id"],)
                ).fetchone()
                if existing is None:
                    result["new"] += 1
                elif existing == (note["content"], note["created_at"]):
                    result["unchanged"] += 1
                else:
                    result["conflicts"].append(note["id"])
        return result

    @staticmethod
    def _import_snapshot(connection, notes):
        checksum = hashlib.sha256(json.dumps(notes, sort_keys=True).encode())
        for note in notes:
            row = connection.execute("SELECT content, created_at FROM notes WHERE id = ?",
                                     (note["id"],)).fetchone()
            checksum.update(json.dumps(row).encode())
        return checksum.hexdigest()

    def import_file(self, path, *, copy_conflicts=False, expected_snapshot=None):
        notes = self.read_import(path)
        imported = 0
        conflicts = []
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if expected_snapshot is not None and expected_snapshot != self._import_snapshot(connection, notes):
                raise ValueError("Backup or destination changed. Review the import again.")
            for note in notes:
                existing = connection.execute(
                    "SELECT content, created_at FROM notes WHERE id = ?", (note["id"],)
                ).fetchone()
                if existing:
                    if existing != (note["content"], note["created_at"]):
                        if not copy_conflicts:
                            raise ValueError("Note ID conflict: " + str(note["id"]))
                        conflicts.append(note)
                    continue
                connection.execute(
                    "INSERT INTO notes(id,content,created_at) VALUES (?,?,?)",
                    (note["id"], note["content"], note["created_at"]),
                )
                imported += 1
            # Allocate copies only after all original IDs have been reserved.
            if conflicts:
                connection.execute("CREATE TABLE IF NOT EXISTS import_copies (backup TEXT, source INTEGER, "
                                   "target INTEGER NOT NULL, PRIMARY KEY(backup, source))")
                backup = hashlib.sha256(json.dumps(notes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            for note in conflicts:
                existing_copy = connection.execute(
                    "SELECT 1 FROM import_copies JOIN notes ON notes.id = import_copies.target "
                    "WHERE backup = ? AND source = ? AND content = ? AND created_at = ?",
                    (backup, note["id"], note["content"], note["created_at"])
                ).fetchone()
                if not existing_copy:
                    cursor = connection.execute("INSERT INTO notes(content,created_at) VALUES (?,?)",
                                                (note["content"], note["created_at"]))
                    connection.execute("INSERT OR REPLACE INTO import_copies VALUES (?,?,?)",
                                       (backup, note["id"], cursor.lastrowid))
                    imported += 1
        return imported
