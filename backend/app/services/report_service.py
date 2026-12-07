"""Reporting helpers for JSON, CSV and XLSX verification exports."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.registry import source_keys
from app.models import CandidateRecord, MatchResult, Reference, SearchAttempt, VerificationRun, run_references
from app.services.matching_engine import combined_status_many


def _latest_matches(db: Session) -> dict[tuple[int, str], MatchResult]:
    matches: dict[tuple[int, str], MatchResult] = {}
    rows = db.scalars(select(MatchResult).order_by(MatchResult.run_id.desc()))
    for row in rows:
        matches.setdefault((row.reference_id, row.source), row)
    return matches


def _latest_run_sources(db: Session) -> dict[int, list[str]]:
    rows = db.execute(
        select(run_references.c.reference_id, VerificationRun.sources)
        .select_from(run_references)
        .join(VerificationRun, VerificationRun.id == run_references.c.run_id)
        .order_by(VerificationRun.id.desc())
    )
    result: dict[int, list[str]] = {}
    for reference_id, sources in rows:
        result.setdefault(reference_id, list(sources or []))
    return result


def _latest_run_ids(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(run_references.c.reference_id, VerificationRun.id)
        .select_from(run_references)
        .join(VerificationRun, VerificationRun.id == run_references.c.run_id)
        .order_by(VerificationRun.id.desc())
    )
    result: dict[int, int] = {}
    for reference_id, run_id in rows:
        result.setdefault(reference_id, run_id)
    return result


def build_reference_rows(db: Session) -> list[dict]:
    matches = _latest_matches(db)
    run_sources = _latest_run_sources(db)
    run_ids = _latest_run_ids(db)
    registered_sources = source_keys()
    references = db.scalars(select(Reference).order_by(Reference.id))
    rows: list[dict] = []
    for reference in references:
        selected = run_sources.get(reference.id)

        def included(source: str) -> bool:
            return selected is None or source in selected

        wsc = matches.get((reference.id, "wsc")) if included("wsc") else None
        scholar = matches.get((reference.id, "scholar")) if included("scholar") else None
        source_matches = {
            source: match
            for (reference_id, source), match in matches.items()
            if reference_id == reference.id and included(source)
        }
        recent_run_id = run_ids.get(reference.id)
        candidates = db.scalars(
            select(CandidateRecord).where(
                CandidateRecord.reference_id == reference.id,
                CandidateRecord.run_id == recent_run_id,
            )
        ).all() if recent_run_id else []
        attempts = db.scalars(
            select(SearchAttempt).where(
                SearchAttempt.reference_id == reference.id,
                SearchAttempt.run_id == recent_run_id,
            )
        ).all() if recent_run_id else []
        source_statuses = {
            source: source_matches[source].source_status if source in source_matches else "NOT SEARCHED"
            for source in registered_sources
        }
        combined = reference.manual_combined_status or (
            combined_status_many(
                {source: match.source_status for source, match in source_matches.items()}
            )
            if source_matches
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
                **{f"{source}_status": status for source, status in source_statuses.items()},
                "source_statuses": json.dumps(source_statuses, ensure_ascii=False),
                "combined_status": combined,
                "similarity": max((match.confidence for match in source_matches.values()), default=0),
                "differences": "; ".join(
                    difference
                    for match in source_matches.values()
                    for difference in (match.differences or [])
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
