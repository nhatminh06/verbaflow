from __future__ import annotations

import csv
import io
import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from verbaflow_api.glossary.models import (
    EntryCreate,
    EntryRecord,
    GlossaryCreate,
    GlossaryDetail,
    GlossaryRecord,
    GlossaryUpdate,
    now_iso,
)


class GlossaryStore:
    def __init__(self, path: str, max_entries: int = 2_000) -> None:
        self.path, self.max_entries = path, max_entries
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            yield db
        finally:
            db.close()

    def initialize(self) -> None:
        with self.connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
                INSERT INTO schema_version SELECT 1 WHERE NOT EXISTS(SELECT 1 FROM schema_version);
                CREATE TABLE IF NOT EXISTS glossaries(
                  glossary_id TEXT PRIMARY KEY, name TEXT NOT NULL, domain TEXT NOT NULL,
                  enabled INTEGER NOT NULL, revision INTEGER NOT NULL,
                  created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS entries(
                  entry_id TEXT PRIMARY KEY,
                  glossary_id TEXT NOT NULL REFERENCES glossaries(glossary_id) ON DELETE CASCADE,
                  source_language TEXT NOT NULL, target_language TEXT NOT NULL,
                  source_term TEXT NOT NULL, preferred_translation TEXT NOT NULL,
                  alternatives TEXT NOT NULL, example_context TEXT, disambiguation_note TEXT,
                  case_sensitive INTEGER NOT NULL, enabled INTEGER NOT NULL,
                  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                  UNIQUE(glossary_id, source_language, target_language,
                         source_term COLLATE NOCASE));
                """
            )

    def create(self, value: GlossaryCreate) -> GlossaryRecord:
        glossary_id, now = uuid.uuid4().hex, now_iso()
        with self.connection() as db:
            db.execute(
                "INSERT INTO glossaries VALUES(?,?,?,?,?,?,?)",
                (glossary_id, value.name, value.domain, value.enabled, 1, now, now),
            )
            db.commit()
        return self.get(glossary_id)

    def list(self) -> list[GlossaryRecord]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM glossaries ORDER BY name COLLATE NOCASE").fetchall()
        return [self._glossary(row) for row in rows]

    def get(self, glossary_id: str) -> GlossaryRecord:
        with self.connection() as db:
            row = db.execute(
                "SELECT * FROM glossaries WHERE glossary_id=?", (glossary_id,)
            ).fetchone()
        if row is None:
            raise KeyError("glossary_not_found")
        return self._glossary(row)

    def detail(self, glossary_id: str) -> GlossaryDetail:
        glossary = self.get(glossary_id)
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM entries WHERE glossary_id=? ORDER BY source_term COLLATE NOCASE",
                (glossary_id,),
            ).fetchall()
        return GlossaryDetail(**glossary.model_dump(), entries=[self._entry(row) for row in rows])

    def update(self, glossary_id: str, value: GlossaryUpdate) -> GlossaryRecord:
        current = self.get(glossary_id)
        changes = {key: item for key, item in value.model_dump().items() if item is not None}
        updated = current.model_copy(update=changes)
        with self.connection() as db:
            db.execute(
                """UPDATE glossaries SET name=?,domain=?,enabled=?,
                revision=revision+1,updated_at=? WHERE glossary_id=?""",
                (updated.name, updated.domain, updated.enabled, now_iso(), glossary_id),
            )
            db.commit()
        return self.get(glossary_id)

    def delete(self, glossary_id: str) -> None:
        with self.connection() as db:
            if (
                db.execute("DELETE FROM glossaries WHERE glossary_id=?", (glossary_id,)).rowcount
                == 0
            ):
                raise KeyError("glossary_not_found")
            db.commit()

    def add_entry(self, glossary_id: str, value: EntryCreate) -> EntryRecord:
        self.get(glossary_id)
        entry_id, now = uuid.uuid4().hex, now_iso()
        with self.connection() as db:
            count = db.execute(
                "SELECT COUNT(*) FROM entries WHERE glossary_id=?", (glossary_id,)
            ).fetchone()[0]
            if count >= self.max_entries:
                raise ValueError("entry_limit")
            try:
                self._insert(db, entry_id, glossary_id, value, now)
                self._bump(db, glossary_id)
                db.commit()
            except sqlite3.IntegrityError as exc:
                raise ValueError("duplicate_entry") from exc
        return self.entry(entry_id)

    def entry(self, entry_id: str) -> EntryRecord:
        with self.connection() as db:
            row = db.execute("SELECT * FROM entries WHERE entry_id=?", (entry_id,)).fetchone()
        if row is None:
            raise KeyError("entry_not_found")
        return self._entry(row)

    def update_entry(self, entry_id: str, value: EntryCreate) -> EntryRecord:
        current = self.entry(entry_id)
        with self.connection() as db:
            try:
                db.execute(
                    """UPDATE entries SET source_language=?,target_language=?,source_term=?,
                    preferred_translation=?,alternatives=?,example_context=?,disambiguation_note=?,
                    case_sensitive=?,enabled=?,updated_at=? WHERE entry_id=?""",
                    (*self._entry_values(value), now_iso(), entry_id),
                )
                self._bump(db, current.glossary_id)
                db.commit()
            except sqlite3.IntegrityError as exc:
                raise ValueError("duplicate_entry") from exc
        return self.entry(entry_id)

    def delete_entry(self, entry_id: str) -> None:
        current = self.entry(entry_id)
        with self.connection() as db:
            db.execute("DELETE FROM entries WHERE entry_id=?", (entry_id,))
            self._bump(db, current.glossary_id)
            db.commit()

    def import_content(self, glossary_id: str, content: str, format_name: str) -> list[EntryRecord]:
        self.get(glossary_id)
        raw = (
            json.loads(content)
            if format_name == "json"
            else list(csv.DictReader(io.StringIO(content)))
        )
        if not isinstance(raw, list):
            raise ValueError("invalid_import_shape")
        values: list[EntryCreate] = []
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("invalid_entry")
            item = dict(item)
            if isinstance(item.get("alternatives"), str):
                item["alternatives"] = [
                    part.strip() for part in item["alternatives"].split("|") if part.strip()
                ]
            for key in ("case_sensitive", "enabled"):
                if isinstance(item.get(key), str):
                    item[key] = item[key].lower() in {"1", "true", "yes"}
            values.append(EntryCreate.model_validate(item))
        with self.connection() as db:
            existing = db.execute(
                "SELECT COUNT(*) FROM entries WHERE glossary_id=?", (glossary_id,)
            ).fetchone()[0]
            if existing + len(values) > self.max_entries:
                raise ValueError("entry_limit")
            ids, now = [], now_iso()
            try:
                for value in values:
                    entry_id = uuid.uuid4().hex
                    ids.append(entry_id)
                    self._insert(db, entry_id, glossary_id, value, now)
                self._bump(db, glossary_id)
                db.commit()
            except sqlite3.IntegrityError as exc:
                db.rollback()
                raise ValueError("duplicate_entry") from exc
        return [self.entry(entry_id) for entry_id in ids]

    def export_json(self, glossary_id: str) -> str:
        entries = self.detail(glossary_id).entries
        excluded = {"entry_id", "glossary_id", "created_at", "updated_at"}
        return json.dumps(
            [entry.model_dump(exclude=excluded) for entry in entries],
            ensure_ascii=False,
            indent=2,
        )

    def export_csv(self, glossary_id: str) -> str:
        output, fields = io.StringIO(), list(EntryCreate.model_fields)
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for entry in self.detail(glossary_id).entries:
            row = entry.model_dump(include=set(fields))
            row["alternatives"] = "|".join(row["alternatives"])
            for key, value in row.items():
                if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
                    row[key] = "'" + value
            writer.writerow(row)
        return output.getvalue()

    @staticmethod
    def _entry_values(value: EntryCreate) -> tuple[object, ...]:
        return (
            value.source_language,
            value.target_language,
            value.source_term,
            value.preferred_translation,
            json.dumps(value.alternatives, ensure_ascii=False),
            value.example_context,
            value.disambiguation_note,
            value.case_sensitive,
            value.enabled,
        )

    @classmethod
    def _insert(
        cls, db: sqlite3.Connection, entry_id: str, glossary_id: str, value: EntryCreate, now: str
    ) -> None:
        db.execute(
            "INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (entry_id, glossary_id, *cls._entry_values(value), now, now),
        )

    @staticmethod
    def _bump(db: sqlite3.Connection, glossary_id: str) -> None:
        db.execute(
            "UPDATE glossaries SET revision=revision+1,updated_at=? WHERE glossary_id=?",
            (now_iso(), glossary_id),
        )

    @staticmethod
    def _glossary(row: sqlite3.Row) -> GlossaryRecord:
        data = dict(row)
        data["enabled"] = bool(data["enabled"])
        return GlossaryRecord(**data)

    @staticmethod
    def _entry(row: sqlite3.Row) -> EntryRecord:
        data = dict(row)
        data["alternatives"] = json.loads(data["alternatives"])
        data["case_sensitive"] = bool(data["case_sensitive"])
        data["enabled"] = bool(data["enabled"])
        return EntryRecord(**data)
