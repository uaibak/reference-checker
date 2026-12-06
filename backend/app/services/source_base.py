"""Shared primitives for the two independent source clients."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import SearchCache, SourceStatus


@dataclass
class SourceCandidate:
    title: str | None = None
    authors: list[str] = field(default_factory=list)
    year: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    url: str | None = None
    record_id: str | None = None
    citation_count: int | None = None
    raw_record: str | None = None
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "authors": self.authors,
            "year": self.year,
            "journal": self.journal,
            "volume": self.volume,
            "issue": self.issue,
            "pages": self.pages,
            "doi": self.doi,
            "url": self.url,
            "record_id": self.record_id,
            "citation_count": self.citation_count,
            "raw_record": self.raw_record,
            "retrieved_at": self.retrieved_at,
        }


@dataclass
class SearchAttemptResult:
    strategy: str
    query: str
    status: str
    url: str | None = None
    result_count: int = 0
    error_message: str | None = None
    retries: int = 0
    raw_excerpt: str | None = None
    candidates: list[SourceCandidate] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "query": self.query,
            "status": self.status,
            "url": self.url,
            "result_count": self.result_count,
            "error_message": self.error_message,
            "retries": self.retries,
            "raw_excerpt": self.raw_excerpt,
            "candidates": [c.as_dict() for c in self.candidates],
        }


@dataclass
class SourceSearchResult:
    source: str
    attempts: list[SearchAttemptResult] = field(default_factory=list)
    candidates: list[SourceCandidate] = field(default_factory=list)

    @property
    def status(self) -> str:
        if any(a.status == SourceStatus.FOUND for a in self.attempts) or self.candidates:
            return SourceStatus.FOUND
        if any(a.status == SourceStatus.SEARCH_ERROR for a in self.attempts):
            if any(a.status in (SourceStatus.POSSIBLE_MATCH, SourceStatus.MANUAL_REVIEW) for a in self.attempts):
                return SourceStatus.MANUAL_REVIEW
            return SourceStatus.SEARCH_ERROR
        if any(a.status == SourceStatus.MANUAL_REVIEW for a in self.attempts):
            return SourceStatus.MANUAL_REVIEW
        if any(a.status == SourceStatus.POSSIBLE_MATCH for a in self.attempts):
            return SourceStatus.POSSIBLE_MATCH
        return SourceStatus.NOT_FOUND

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "status": self.status,
            "attempts": [a.as_dict() for a in self.attempts],
            "candidates": [c.as_dict() for c in self.candidates],
        }


async def retry_async(func: Callable, *args: Any, **kwargs: Any) -> tuple[Any, int, str | None]:
    settings = get_settings()
    attempts = max(0, settings.max_retries) + 1
    last_error: str | None = None
    for index in range(attempts):
        try:
            result = func(*args, **kwargs)
            if inspect.isawaitable(result):
                result = await result
            return result, index, None
        except Exception as exc:  # noqa: BLE001 - source failures become explicit statuses
            last_error = f"{type(exc).__name__}: {exc}"
            if index < attempts - 1:
                await asyncio.sleep(settings.retry_backoff_seconds * (2**index))
    return None, attempts - 1, last_error


def cache_key(source: str, query: str) -> str:
    return hashlib.sha256(f"{source}|{query}".encode("utf-8")).hexdigest()


def read_cache(db: Session, source: str, query: str) -> dict | None:
    settings = get_settings()
    row = db.get(SearchCache, cache_key(source, query))
    if not row:
        return None
    created_at = row.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600
    if age_hours > settings.cache_ttl_hours:
        db.delete(row)
        db.commit()
        return None
    return row.payload


def write_cache(db: Session, source: str, query: str, payload: dict) -> None:
    key = cache_key(source, query)
    row = db.get(SearchCache, key)
    if row:
        row.payload = payload
        row.created_at = datetime.now(timezone.utc)
    else:
        db.add(SearchCache(cache_key=key, source=source, payload=payload))
    db.commit()
