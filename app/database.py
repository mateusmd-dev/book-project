"""Camada de persistência (SQLite)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

_TAG_SEP = "\x1f"  # separador seguro para GROUP_CONCAT

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tags (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS entries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL,
    raw_text     TEXT NOT NULL,
    title        TEXT NOT NULL,
    concept_json TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entry_tags (
    entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    tag_id   INTEGER NOT NULL REFERENCES tags(id)    ON DELETE CASCADE,
    PRIMARY KEY (entry_id, tag_id)
);
"""


@dataclass
class Entry:
    id: int
    kind: str
    raw_text: str
    title: str
    concept: dict[str, str]
    created_at: str
    tags: list[str] = field(default_factory=list)


class Database:
    """Acesso ao banco. Use sempre a partir da thread principal."""

    def __init__(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def list_tags(self) -> list[str]:
        rows = self._conn.execute("SELECT name FROM tags ORDER BY name").fetchall()
        return [row["name"] for row in rows]

    def add_tag(self, name: str) -> bool:
        """Adiciona uma tag. Retorna False se ela já existir."""
        try:
            with self._conn:
                self._conn.execute("INSERT INTO tags (name) VALUES (?)", (name,))
        except sqlite3.IntegrityError:
            return False
        return True

    def delete_tag(self, name: str) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM tags WHERE name = ?", (name,))

    def add_entry(
        self,
        kind: str,
        raw_text: str,
        title: str,
        concept: dict[str, str],
        tags: list[str],
    ) -> int:
        """Salva um brainstorm processado e devolve o id criado."""
        created_at = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO entries (kind, raw_text, title, concept_json, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    kind,
                    raw_text,
                    title,
                    json.dumps(concept, ensure_ascii=False),
                    created_at,
                ),
            )
            entry_id = cursor.lastrowid
            for name in tags:
                self._conn.execute(
                    "INSERT OR IGNORE INTO entry_tags (entry_id, tag_id) "
                    "SELECT ?, id FROM tags WHERE name = ?",
                    (entry_id, name),
                )
        return entry_id

    def get_entry(self, entry_id: int) -> Entry | None:
        entries = self._query(["e.id = ?"], [entry_id])
        return entries[0] if entries else None

    def list_entries(
        self,
        search: str = "",
        tag: str | None = None,
        kind: str | None = None,
    ) -> list[Entry]:
        """Lista brainstorms (mais recentes primeiro), com filtros opcionais."""
        where: list[str] = []
        params: list = []

        if search:
            escaped = (
                search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            like = f"%{escaped}%"
            where.append(
                "(e.title LIKE ? ESCAPE '\\' "
                "OR e.raw_text LIKE ? ESCAPE '\\' "
                "OR e.concept_json LIKE ? ESCAPE '\\')"
            )
            params += [like, like, like]
        if tag:
            where.append(
                "e.id IN (SELECT et2.entry_id FROM entry_tags et2 "
                "JOIN tags t2 ON t2.id = et2.tag_id WHERE t2.name = ?)"
            )
            params.append(tag)
        if kind:
            where.append("e.kind = ?")
            params.append(kind)

        return self._query(where, params)

    def delete_entry(self, entry_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))

    def _query(self, where: list[str], params: list) -> list[Entry]:
        sql = (
            "SELECT e.id, e.kind, e.raw_text, e.title, e.concept_json, e.created_at, "
            f"COALESCE(GROUP_CONCAT(t.name, char(31)), '') AS tags "
            "FROM entries e "
            "LEFT JOIN entry_tags et ON et.entry_id = e.id "
            "LEFT JOIN tags t ON t.id = et.tag_id "
        )
        if where:
            sql += "WHERE " + " AND ".join(where) + " "
        sql += "GROUP BY e.id ORDER BY e.created_at DESC, e.id DESC"

        rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_entry(row) for row in rows]

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> Entry:
        return Entry(
            id=row["id"],
            kind=row["kind"],
            raw_text=row["raw_text"],
            title=row["title"],
            concept=json.loads(row["concept_json"]),
            created_at=row["created_at"],
            tags=sorted(row["tags"].split(_TAG_SEP), key=str.casefold)
            if row["tags"]
            else [],
        )
