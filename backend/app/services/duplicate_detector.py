"""Citation duplicate detection.

Evidence priority: DOI > normalized title + year > normalized full citation.
Detection is run before import so duplicates are never verified twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Reference
from app.services.reference_parser import normalize_doi, normalize_text


@dataclass
class DuplicateMatch:
    matched_id: int | None
    matched_reference_number: str | None
    reason: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "matched_id": self.matched_id,
            "matched_reference_number": self.matched_reference_number,
            "reason": self.reason,
        }


def signatures(reference: dict[str, Any]) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    doi = normalize_doi(reference.get("doi"))
    if doi:
        result.append(("doi", f"doi:{doi}"))

    title = normalize_text(reference.get("title"))
    year = str(reference.get("year") or "").strip()
    if title and year:
        result.append(("title_year", f"title_year:{title}|{year}"))

    original = normalize_text(reference.get("original_citation"))
    if original:
        result.append(("citation", f"citation:{original}"))
    return result


def build_signature_index(references: Iterable[Reference]) -> dict[str, DuplicateMatch]:
    index: dict[str, DuplicateMatch] = {}
    for reference in references:
        match = DuplicateMatch(reference.id, reference.reference_number, "")
        for _, signature in signatures(
            {
                "doi": reference.doi,
                "title": reference.title,
                "year": reference.year,
                "original_citation": reference.original_citation,
            }
        ):
            index.setdefault(signature, match)
    return index


class DuplicateDetector:
    def __init__(self, db: Session):
        self.db = db
        self.index = build_signature_index(db.scalars(select(Reference)))

    def check(self, reference: dict[str, Any]) -> DuplicateMatch | None:
        for reason, signature in signatures(reference):
            existing = self.index.get(signature)
            if existing:
                return DuplicateMatch(
                    existing.matched_id,
                    existing.matched_reference_number,
                    reason,
                )
        return None

    def register(self, reference: dict[str, Any], reference_id: int, reference_number: str | None) -> None:
        match = DuplicateMatch(reference_id, reference_number, "")
        for _, signature in signatures(reference):
            self.index.setdefault(signature, match)
