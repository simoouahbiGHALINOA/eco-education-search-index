"""Validated lexical search for education resources, courses, and cohorts."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from pathlib import Path
from typing import Any, Mapping
from uuid import uuid4

_KINDS = {"cohort", "course", "resource"}
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_FIELD_WEIGHTS = {"title": 3.0, "subject": 2.2, "tags": 2.0, "description": 1.0}
_TEXT_FIELDS = ("title", "subject", "tags", "description")


def _tokens(text: str) -> list[str]:
    return [match.group(0).casefold() for match in _TOKEN.finditer(text)]


def _text(value: Any, field: str, *, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    result = value.strip()
    if required and not result:
        raise ValueError(f"{field} must not be empty")
    return result


class EcoEducationSearchIndexStore:
    """SQLite-backed document store and weighted inverted term index."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        self._memory_uri = (
            f"file:education-search-{uuid4().hex}?mode=memory&cache=shared"
            if self.database == ":memory:"
            else None
        )
        self._memory_anchor = (
            sqlite3.connect(self._memory_uri, uri=True) if self._memory_uri else None
        )
        with self._connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS documents "
                "(document_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS terms "
                "(document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE, "
                "term TEXT NOT NULL, field TEXT NOT NULL, frequency INTEGER NOT NULL, "
                "PRIMARY KEY (document_id, term, field))"
            )
            connection.execute("CREATE INDEX IF NOT EXISTS terms_by_term ON terms(term)")

    def _connect(self) -> sqlite3.Connection:
        if self._memory_uri is not None:
            return sqlite3.connect(self._memory_uri, uri=True, timeout=30)
        return sqlite3.connect(self.database, timeout=30)

    @staticmethod
    def _normalize_document(document: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(document, Mapping):
            raise ValueError("document must be a mapping")
        document_id = _text(document.get("id"), "id", required=True)
        if len(document_id) > 128:
            raise ValueError("id must be at most 128 characters")
        kind = document.get("kind")
        if not isinstance(kind, str) or kind not in _KINDS:
            raise ValueError("kind must be one of: cohort, course, resource")
        normalized: dict[str, Any] = {
            "id": document_id,
            "kind": kind,
            "title": _text(document.get("title"), "title", required=True),
            "description": _text(document.get("description", ""), "description"),
            "subject": _text(document.get("subject", ""), "subject"),
            "level": _text(document.get("level", ""), "level"),
            "cohort_id": _text(document.get("cohort_id", ""), "cohort_id"),
        }
        tags = document.get("tags", [])
        if not isinstance(tags, (list, tuple)) or any(not isinstance(tag, str) for tag in tags):
            raise ValueError("tags must be a list of strings")
        normalized["tags"] = sorted({tag.strip() for tag in tags if tag.strip()})
        if any(len(value) > 4096 for value in normalized.values() if isinstance(value, str)):
            raise ValueError("text fields must be at most 4096 characters")
        if any(len(tag) > 128 for tag in normalized["tags"]):
            raise ValueError("tags must be at most 128 characters")
        return normalized

    def index_document(self, document: Mapping[str, Any]) -> dict[str, Any]:
        """Insert or replace a validated resource, course, or cohort document."""
        normalized = self._normalize_document(document)
        encoded = json.dumps(
            normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        field_terms: dict[tuple[str, str], int] = {}
        for field in _TEXT_FIELDS:
            text = " ".join(normalized["tags"]) if field == "tags" else normalized[field]
            for term in _tokens(text):
                key = (term, field)
                field_terms[key] = field_terms.get(key, 0) + 1

        with self._connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO documents(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload=excluded.payload",
                (normalized["id"], encoded),
            )
            connection.execute(
                "DELETE FROM terms WHERE document_id = ?", (normalized["id"],)
            )
            connection.executemany(
                "INSERT INTO terms(document_id, term, field, frequency) VALUES (?, ?, ?, ?)",
                [
                    (normalized["id"], term, field, frequency)
                    for (term, field), frequency in field_terms.items()
                ],
            )
        return normalized

    @staticmethod
    def _validate_filter(value: Any, field: str) -> str | None:
        if value is None:
            return None
        result = _text(value, field, required=True)
        if len(result) > 128:
            raise ValueError(f"{field} must be at most 128 characters")
        return result

    def search(
        self,
        query: str,
        *,
        kind: str | None = None,
        subject: str | None = None,
        level: str | None = None,
        cohort_id: str | None = None,
        tags: list[str] | tuple[str, ...] | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Return matching documents ranked by weighted term relevance.

        When multiple query terms are supplied, a document may match any term;
        documents matching more terms naturally receive higher scores.
        """
        query = _text(query, "query", required=True)
        if len(query) > 200:
            raise ValueError("query must be at most 200 characters")
        query_terms = list(dict.fromkeys(_tokens(query)))
        if not query_terms:
            raise ValueError("query must contain at least one searchable word")
        if kind is not None and (
            not isinstance(kind, str) or kind not in _KINDS
        ):
            raise ValueError("kind must be one of: cohort, course, resource")
        kind = self._validate_filter(kind, "kind")
        subject = self._validate_filter(subject, "subject")
        level = self._validate_filter(level, "level")
        cohort_id = self._validate_filter(cohort_id, "cohort_id")
        if tags is None:
            required_tags: set[str] = set()
        else:
            if not isinstance(tags, (list, tuple)) or any(not isinstance(tag, str) for tag in tags):
                raise ValueError("tags must be a list of strings")
            required_tags = {tag.strip().casefold() for tag in tags if tag.strip()}
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer from 1 to 100")

        placeholders = ",".join("?" for _ in query_terms)
        with self._connect() as connection:
            total_documents = connection.execute(
                "SELECT COUNT(*) FROM documents"
            ).fetchone()[0]
            if total_documents == 0:
                return []
            rows = connection.execute(
                f"SELECT terms.document_id, terms.term, terms.field, terms.frequency, "
                f"documents.payload, (SELECT COUNT(DISTINCT t2.document_id) "
                f"FROM terms AS t2 WHERE t2.term = terms.term) AS document_frequency "
                f"FROM terms JOIN documents USING (document_id) "
                f"WHERE terms.term IN ({placeholders})",
                query_terms,
            ).fetchall()
        scores: dict[str, float] = {}
        payloads: dict[str, dict[str, Any]] = {}
        for document_id, term, field, frequency, payload, doc_frequency in rows:
            inverse_frequency = math.log(
                1 + (total_documents - doc_frequency + 0.5) / (doc_frequency + 0.5)
            )
            contribution = (
                inverse_frequency
                * _FIELD_WEIGHTS[field]
                * frequency
                / (frequency + 1.2)
            )
            scores[document_id] = scores.get(document_id, 0.0) + contribution
            payloads[document_id] = json.loads(payload)

        matches = []
        for document_id, score in scores.items():
            document = payloads[document_id]
            if kind is not None and document["kind"] != kind:
                continue
            if subject is not None and document["subject"].casefold() != subject.casefold():
                continue
            if level is not None and document["level"].casefold() != level.casefold():
                continue
            if cohort_id is not None and document["cohort_id"].casefold() != cohort_id.casefold():
                continue
            document_tags = {tag.casefold() for tag in document["tags"]}
            if not required_tags.issubset(document_tags):
                continue
            matches.append({**document, "score": round(score, 6)})
        matches.sort(key=lambda result: (-result["score"], result["title"].casefold(), result["id"]))
        return matches[:limit]


__all__ = ["EcoEducationSearchIndexStore"]
