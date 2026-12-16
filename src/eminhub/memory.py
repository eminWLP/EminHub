"""Explicit local notes stored in SQLite."""
from pathlib import Path
from contextlib import closing, contextmanager
import sqlite3


class Memory:
    def __init__(self, database):
        self.database = Path(database).expanduser().resolve()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS notes ("
                "id INTEGER PRIMARY KEY, content TEXT NOT NULL, "
                "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.database, timeout=5)) as connection:
            connection.create_function("casefold", 1, str.casefold, deterministic=True)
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
