"""Verification orchestration: independent source searches, matching and progress."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.factory import get_adapter
from app.adapters.registry import source_keys
from app.database import SessionLocal
from app.models import (
    CandidateRecord,
    MatchResult,
    Reference,
    SearchAttempt,
    SourceStatus,
    VerificationRun,
)
from app.schemas import VerificationRunCreate
from app.services.matching_engine import combined_status_many, select_best, source_status
from app.services.source_base import SearchAttemptResult, SourceSearchResult

_tasks: dict[int, asyncio.Task] = {}
_cancel_events: dict[int, asyncio.Event] = {}


def reference_to_dict(reference: Reference) -> dict:
    return {
        "id": reference.id,
        "reference_number": reference.reference_number,
        "original_citation": reference.original_citation,
        "title": reference.title,
        "authors": reference.authors or [],
        "first_author": reference.first_author,
        "year": reference.year,
        "journal": reference.journal,
        "volume": reference.volume,
        "issue": reference.issue,
        "pages": reference.pages,
        "doi": reference.doi,
    }


def start_verification(db: Session, payload: VerificationRunCreate) -> VerificationRun:
    sources = [source.lower() for source in payload.sources]
    valid_sources = set(source_keys())
    unknown = [source for source in sources if source not in valid_sources]
    if unknown:
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}")
    if not sources:
        raise ValueError("At least one source must be selected")

    if payload.reference_ids:
        references = list(
            db.scalars(select(Reference).where(Reference.id.in_(payload.reference_ids)))
        )
    elif payload.batch_id:
        references = list(
            db.scalars(select(Reference).where(Reference.batch_id == payload.batch_id))
        )
    else:
        references = list(db.scalars(select(Reference)))

    if not references:
        raise ValueError("No references found for verification")

    run = VerificationRun(
        status="RUNNING",
        sources=sources,
        total_references=len(references),
        references=references,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    cancel_event = asyncio.Event()
    _cancel_events[run.id] = cancel_event
    _tasks[run.id] = asyncio.create_task(_run_verification(run.id, [r.id for r in references], sources))
    return run


def cancel_verification(run_id: int) -> bool:
    event = _cancel_events.get(run_id)
    if event is None:
        return False
    event.set()
    return True


def _make_stop_callback(ref_dict: dict):
    """Stop generating queries once a high-confidence match is available."""

    def should_stop(candidates) -> bool:
        evaluations = select_best(ref_dict, [candidate.as_dict() for candidate in candidates])
        return any(e.status == SourceStatus.FOUND for e in evaluations)

    return should_stop


async def _run_verification(run_id: int, reference_ids: list[int], sources: list[str]) -> None:
    db = SessionLocal()
    try:
        for index, reference_id in enumerate(reference_ids, start=1):
            if _cancel_events.get(run_id) and _cancel_events[run_id].is_set():
                run = db.get(VerificationRun, run_id)
                if run:
                    run.status = "CANCELLED"
                    run.finished_at = datetime.now(timezone.utc)
                    db.commit()
                return

            run = db.get(VerificationRun, run_id)
            reference = db.get(Reference, reference_id)
            if not run or not reference:
                continue
            run.current_reference_id = reference_id
            run.current_stage = "STARTED"
            db.commit()

            ref_dict = reference_to_dict(reference)
            source_states: dict[str, tuple[str, float]] = {}

            for source in sources:
                if _cancel_events.get(run_id) and _cancel_events[run_id].is_set():
                    break
                run.current_stage = f"{source.upper()}_SEARCH"
                db.commit()
                try:
                    client = get_adapter(source, db)
                    search_result: SourceSearchResult = await client.search(
                        ref_dict, stop_callback=_make_stop_callback(ref_dict)
                    )
                except Exception as exc:  # noqa: BLE001 - a source must never abort the other
                    search_result = SourceSearchResult(source=source)
                    search_result.attempts.append(
                        SearchAttemptResult(
                            strategy="client_error",
                            query="",
                            status=SourceStatus.SEARCH_ERROR,
                            error_message=f"{type(exc).__name__}: {exc}",
                        )
                    )

                state = _persist_source_result(db, run_id, reference_id, source, search_result, ref_dict)
                source_states[source] = state
                if state[0] == SourceStatus.SEARCH_ERROR:
                    run.error_count += 1

            selected_statuses = {
                source: state[0]
                for source, state in source_states.items()
            }
            final_status = combined_status_many(selected_statuses)
            for match in db.scalars(
                select(MatchResult).where(
                    MatchResult.run_id == run_id, MatchResult.reference_id == reference_id
                )
            ):
                match.combined_status = final_status

            run = db.get(VerificationRun, run_id)
            run.processed_references = index
            run.current_stage = "COMPLETED"
            db.commit()

        run = db.get(VerificationRun, run_id)
        if run and run.status == "RUNNING":
            run.status = "COMPLETED"
            run.finished_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        _tasks.pop(run_id, None)
        _cancel_events.pop(run_id, None)
        db.close()


def _persist_source_result(
    db: Session,
    run_id: int,
    reference_id: int,
    source: str,
    search_result: SourceSearchResult,
    ref_dict: dict,
) -> tuple[str, float]:
    seen: set[str] = set()
    candidate_rows: list[CandidateRecord] = []
    for attempt_data in search_result.attempts:
        attempt = SearchAttempt(
            run_id=run_id,
            reference_id=reference_id,
            source=source,
            strategy=attempt_data.strategy,
            query=attempt_data.query,
            url=attempt_data.url,
            status=attempt_data.status,
            error_message=attempt_data.error_message,
            retries=attempt_data.retries,
            result_count=attempt_data.result_count,
            raw_excerpt=attempt_data.raw_excerpt,
        )
        db.add(attempt)
        db.flush()
        for data in attempt_data.candidates:
            fingerprint = (
                data.doi
                or data.url
                or (data.title or "")[:120].lower()
            )
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            row = CandidateRecord(
                attempt_id=attempt.id,
                run_id=run_id,
                reference_id=reference_id,
                source=source,
                record_id=data.record_id,
                title=data.title,
                authors=data.authors,
                year=data.year,
                journal=data.journal,
                volume=data.volume,
                issue=data.issue,
                pages=data.pages,
                doi=data.doi,
                citation_count=data.citation_count,
                url=data.url,
                raw_record=data.raw_record,
            )
            db.add(row)
            candidate_rows.append(row)
    db.flush()

    candidate_dicts = [
        {
            "title": row.title,
            "authors": row.authors or [],
            "year": row.year,
            "journal": row.journal,
            "doi": row.doi,
            "url": row.url,
            "raw_record": row.raw_record,
        }
        for row in candidate_rows
    ]
    evaluations = select_best(ref_dict, candidate_dicts)
    status = source_status(evaluations, search_result.status)
    best = evaluations[0] if evaluations else None
    selected_id = None
    if best:
        for row in candidate_rows:
            if (
                best.candidate.get("title") == row.title
                and best.candidate.get("url") == row.url
            ):
                selected_id = row.id
                break

    db.add(
        MatchResult(
            run_id=run_id,
            reference_id=reference_id,
            source=source,
            source_status=status,
            selected_candidate_id=selected_id,
            title_similarity=best.title_similarity if best else 0.0,
            author_similarity=best.author_similarity if best else 0.0,
            journal_similarity=best.journal_similarity if best else 0.0,
            year_match=best.year_match if best else False,
            doi_match=best.doi_match if best else False,
            confidence=best.confidence if best else 0.0,
            differences=best.differences if best else [],
            evidence=best.evidence if best else [],
        )
    )
    db.commit()
    return status, best.confidence if best else 0.0
