"""Opt-in, read-only SQLite storage for the approved synthetic catalog.

Only the fixed synthetic fixture can initialize this database.  The runtime
connection is read-only; this module has no path for importing real reports.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from maintenance_platform.contracts.enums import KnowledgeCategory, RecordStatus
from maintenance_platform.knowledge.repository import (
    SYNTHETIC_CATALOG_VERSION,
    SyntheticKnowledgeRecord,
    _SYNTHETIC_RECORDS,
)


_SCHEMA = """
CREATE TABLE catalog_meta (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    catalog_version TEXT NOT NULL CHECK (length(catalog_version) > 0),
    material_kind TEXT NOT NULL CHECK (material_kind = 'synthetic_validation')
);
CREATE TABLE synthetic_knowledge (
    knowledge_id TEXT PRIMARY KEY,
    record_version INTEGER NOT NULL CHECK (record_version > 0),
    knowledge_category TEXT NOT NULL CHECK (knowledge_category IN ('fault_knowledge', 'maintenance_knowledge')),
    title TEXT NOT NULL CHECK (length(title) > 0),
    summary_text TEXT NOT NULL CHECK (length(summary_text) > 0),
    equipment_scope TEXT NOT NULL CHECK (equipment_scope = 'sea_water_cooling_strainer'),
    phenomenon_scope TEXT NOT NULL,
    context_codes TEXT NOT NULL,
    applicability_conditions TEXT NOT NULL,
    limitations TEXT NOT NULL,
    keywords TEXT NOT NULL,
    record_status TEXT NOT NULL CHECK (record_status IN ('active', 'withdrawn', 'superseded'))
);
CREATE INDEX synthetic_active_scope ON synthetic_knowledge
    (record_status, knowledge_category, equipment_scope);
"""

_COLUMNS = """knowledge_id, record_version, knowledge_category, title,
summary_text, equipment_scope, phenomenon_scope, context_codes,
applicability_conditions, limitations, keywords, record_status"""


def create_synthetic_catalog(path: str | Path) -> None:
    """Create one new catalog from fixed fixtures; never overwrite a file."""

    target = Path(path).expanduser().resolve()
    if not target.parent.is_dir():
        raise FileNotFoundError("catalog parent directory does not exist")
    # mode=x gives an exclusive create, including when two initializers race.
    with target.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(target)) as connection:
            with connection:
                connection.executescript(_SCHEMA)
                connection.execute(
                    "INSERT INTO catalog_meta VALUES (1, ?, 'synthetic_validation')",
                    (SYNTHETIC_CATALOG_VERSION,),
                )
                connection.executemany(
                    f"INSERT INTO synthetic_knowledge ({_COLUMNS}) VALUES ({','.join('?' for _ in range(12))})",
                    (
                    (
                        record.knowledge_id,
                        record.record_version,
                        record.knowledge_category.value,
                        record.title,
                        record.summary_text,
                        record.equipment_scope,
                        json.dumps(record.phenomenon_scope, ensure_ascii=False),
                        json.dumps(record.context_codes, ensure_ascii=False),
                        json.dumps(record.applicability_conditions, ensure_ascii=False),
                        json.dumps(record.limitations, ensure_ascii=False),
                        json.dumps(record.keywords, ensure_ascii=False),
                        record.record_status.value,
                    )
                        for record in _SYNTHETIC_RECORDS
                    ),
                )
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def _text_tuple(value: str) -> tuple[str, ...]:
    parsed = json.loads(value)
    if not isinstance(parsed, list) or any(not isinstance(item, str) for item in parsed):
        raise ValueError("invalid synthetic catalog array")
    return tuple(parsed)


class SqliteSyntheticKnowledgeRepository:
    """A read-only KnowledgeRepository for one immutable catalog file."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).expanduser().resolve()
        # Validate before accepting the repository as a search source.
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT catalog_version, material_kind FROM catalog_meta WHERE singleton = 1"
            ).fetchone()
            if row != (SYNTHETIC_CATALOG_VERSION, "synthetic_validation"):
                raise ValueError("unsupported or invalid synthetic catalog")
            count = connection.execute("SELECT COUNT(*) FROM synthetic_knowledge").fetchone()[0]
            if count != len(_SYNTHETIC_RECORDS):
                raise ValueError("synthetic catalog contents are incomplete")
        expected = tuple(sorted(_SYNTHETIC_RECORDS, key=lambda item: item.knowledge_id))
        if self.list_active() != expected:
            raise ValueError("synthetic catalog differs from approved fixtures")

    def _connect(self) -> sqlite3.Connection:
        if not self._path.is_file():
            raise FileNotFoundError("synthetic catalog does not exist")
        connection = sqlite3.connect(f"{self._path.as_uri()}?mode=ro", uri=True)
        connection.execute("PRAGMA query_only = ON")
        return connection

    @property
    def catalog_version(self) -> str:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT catalog_version FROM catalog_meta WHERE singleton = 1"
            ).fetchone()
            if row is None or row[0] != SYNTHETIC_CATALOG_VERSION:
                raise ValueError("synthetic catalog version changed")
            return row[0]

    def list_active(self) -> tuple[SyntheticKnowledgeRecord, ...]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM synthetic_knowledge WHERE record_status = 'active' ORDER BY knowledge_id"
            ).fetchall()
        return tuple(
            SyntheticKnowledgeRecord(
                knowledge_id=row[0],
                record_version=row[1],
                knowledge_category=KnowledgeCategory(row[2]),
                title=row[3],
                summary_text=row[4],
                equipment_scope=row[5],
                phenomenon_scope=_text_tuple(row[6]),
                context_codes=_text_tuple(row[7]),
                applicability_conditions=_text_tuple(row[8]),
                limitations=_text_tuple(row[9]),
                keywords=_text_tuple(row[10]),
                record_status=RecordStatus(row[11]),
            )
            for row in rows
        )
