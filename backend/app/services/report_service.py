"""Reporting helpers for JSON, CSV and XLSX verification exports."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CandidateRecord, MatchResult, Reference, SearchAttempt
from app.services.matching_engine import combined_status as compute_combined_status


def _latest_matches(db: Session) -> dict[tuple[int, str], MatchResult]:
    matches: dict[tuple[int, str], MatchResult] = {}
    rows = db.scalars(select(MatchResult).order_by(MatchResult.run_id.desc()))
    for row in rows:
        matches.setdefault((row.reference_id, row.source), row)
    return matches


def build_reference_rows(db: Session) -> list[dict]:
    matches = _latest_matches(db)
    references = db.scalars(select(Reference).order_by(Reference.id))
    rows: list[dict] = []
    for reference in references:
        wsc = matches.get((reference.id, "wsc"))
        scholar = matches.get((reference.id, "scholar"))
        candidates = db.scalars(
            select(CandidateRecord).where(CandidateRecord.reference_id == reference.id)
        )
        attempts = db.scalars(
            select(SearchAttempt).where(SearchAttempt.reference_id == reference.id)
        )
        combined = reference.manual_combined_status or (
            compute_combined_status(
                wsc.source_status if wsc else "NOT SEARCHED",
                scholar.source_status if scholar else "NOT SEARCHED",
            )
            if (wsc or scholar)
            else "PENDING"
        )
        rows.append(
            {
                "reference_no": reference.reference_number,
                "original_citation": reference.original_citation,
                "title": reference.title,
                "first_author": reference.first_author,
                "authors": ", ".join(reference.authors or []),
                "year": reference.year,
                "journal": reference.journal,
                "volume": reference.volume,
                "issue": reference.issue,
                "pages": reference.pages,
                "doi": reference.doi,
                "publication_type": reference.publication_type,
                "parsing_confidence": reference.parsing_confidence,
                "needs_review": reference.needs_review,
                "wsc_status": wsc.source_status if wsc else "NOT SEARCHED",
                "scholar_status": scholar.source_status if scholar else "NOT SEARCHED",
                "combined_status": combined,
                "similarity": max(wsc.confidence if wsc else 0, scholar.confidence if scholar else 0),
                "differences": "; ".join(
                    list((wsc.differences or []) if wsc else []) + list((scholar.differences or []) if scholar else [])
                ),
                "candidate_urls": " | ".join(
                    url for candidate in candidates if (url := candidate.url)
                ),
                "search_queries": " | ".join(attempt.query for attempt in attempts if attempt.query),
                "errors": " | ".join(
                    error
                    for attempt in attempts
                    if (error := attempt.error_message)
                ),
            }
        )
    return rows


def export_report(db: Session, export_format: str = "json") -> tuple[bytes, str, str]:
    rows = build_reference_rows(db)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    if export_format == "json":
        payload = json.dumps(
            {"generated_at": datetime.now(timezone.utc).isoformat(), "references": rows},
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")
        return payload, "application/json", f"verification-report-{timestamp}.json"

    frame = pd.DataFrame(rows)
    if export_format == "csv":
        return (
            frame.to_csv(index=False).encode("utf-8-sig"),
            "text/csv",
            f"verification-report-{timestamp}.csv",
        )
    if export_format == "xlsx":
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            frame.to_excel(writer, index=False, sheet_name="Verification")
        return (
            buffer.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"verification-report-{timestamp}.xlsx",
        )
    raise ValueError(f"Unsupported export format: {export_format}")
