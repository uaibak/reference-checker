from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import CandidateRecord, MatchResult, Reference, ReviewDecision, VerificationRun
from app.schemas import (
    ConfigStatus,
    DashboardStats,
    DuplicateInfo,
    ImportResult,
    PreviewResult,
    ReferenceCreate,
    ReferenceDetailOut,
    ReferenceOut,
    ReferenceUpdate,
    ReportOut,
    ReviewCreate,
    ReviewOut,
    RunOut,
    VerificationRunCreate,
)
from app.services.duplicate_detector import DuplicateDetector
from app.services.file_import import UnsupportedFileError, extract_text
from app.services.matching_engine import combined_status as compute_combined_status
from app.services.reference_parser import parse_bibliography
from app.services.report_service import build_reference_rows, export_report
from app.services.verification_service import cancel_verification, start_verification

router = APIRouter(prefix="/api")


def _latest_matches(db: Session) -> dict[tuple[int, str], MatchResult]:
    matches: dict[tuple[int, str], MatchResult] = {}
    for row in db.scalars(select(MatchResult).order_by(MatchResult.run_id.desc())):
        matches.setdefault((row.reference_id, row.source), row)
    return matches


def _match_label(db: Session, match: MatchResult | None) -> str | None:
    if not match or not match.selected_candidate_id:
        return None
    candidate = db.get(CandidateRecord, match.selected_candidate_id)
    if not candidate:
        return None
    label = candidate.title or candidate.record_id or candidate.url
    if candidate.year:
        label = f"{label} ({candidate.year})"
    return label


def serialize_reference(
    reference: Reference, matches: dict[tuple[int, str], MatchResult], db: Session
) -> dict:
    wsc = matches.get((reference.id, "wsc"))
    scholar = matches.get((reference.id, "scholar"))
    return {
        "id": reference.id,
        "reference_number": reference.reference_number,
        "original_citation": reference.original_citation,
        "source_file": reference.source_file,
        "batch_id": reference.batch_id,
        "authors": reference.authors or [],
        "first_author": reference.first_author,
        "year": reference.year,
        "title": reference.title,
        "journal": reference.journal,
        "volume": reference.volume,
        "issue": reference.issue,
        "pages": reference.pages,
        "doi": reference.doi,
        "publication_type": reference.publication_type,
        "parsing_confidence": reference.parsing_confidence,
        "needs_review": reference.needs_review,
        "parse_notes": reference.parse_notes or [],
        "review_notes": reference.review_notes,
        "manual_combined_status": reference.manual_combined_status,
        "created_at": reference.created_at,
        "wsc_status": wsc.source_status if wsc else "NOT SEARCHED",
        "scholar_status": scholar.source_status if scholar else "NOT SEARCHED",
        "wsc_match": _match_label(db, wsc),
        "scholar_match": _match_label(db, scholar),
        "combined_status": reference.manual_combined_status
        or (
            compute_combined_status(
                wsc.source_status if wsc else "NOT SEARCHED",
                scholar.source_status if scholar else "NOT SEARCHED",
            )
            if (wsc or scholar)
            else "PENDING"
        ),
        "review_status": max(reference.reviews, key=lambda r: r.id).decision if reference.reviews else None,
        "similarity": max(
            wsc.confidence if wsc else 0.0,
            scholar.confidence if scholar else 0.0,
        ),
    }


def _import_parsed(parts: list, db: Session, source_file: str | None) -> ImportResult:
    if not parts:
        raise HTTPException(status_code=400, detail="No references found in input")
    batch_id = uuid.uuid4().hex[:12]
    detector = DuplicateDetector(db)
    rows = []
    skipped: list[DuplicateInfo] = []
    for index, part in enumerate(parts):
        data = part.as_dict()
        duplicate = detector.check(data)
        if duplicate:
            skipped.append(
                DuplicateInfo(
                    index=index,
                    reference_number=data.get("reference_number"),
                    original_citation=data["original_citation"],
                    matched_id=duplicate.matched_id,
                    matched_reference_number=duplicate.matched_reference_number,
                    reason=duplicate.reason,
                )
            )
            continue
        row = Reference(
            batch_id=batch_id,
            source_file=source_file,
            **{key: value for key, value in data.items() if key != "original_citation"},
            original_citation=data["original_citation"],
        )
        db.add(row)
        db.flush()
        detector.register(data, row.id, row.reference_number)
        rows.append(row)
    db.commit()
    matches = _latest_matches(db)
    return ImportResult(
        batch_id=batch_id,
        count=len(rows),
        references=[ReferenceOut.model_validate(serialize_reference(r, matches, db)) for r in rows],
        skipped_duplicates=skipped,
    )


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/config/status", response_model=ConfigStatus)
def config_status() -> ConfigStatus:
    settings = get_settings()
    return ConfigStatus(
        app_env=settings.app_env,
        source_mode=settings.source_mode,
        wsc_adapter=settings.wsc_adapter or settings.source_mode,
        scholar_adapter=settings.scholar_adapter or settings.source_mode,
        scholar_provider=settings.scholar_provider,
        scholar_key_configured=bool(settings.scholar_api_key),
    )


@router.post("/references/preview", response_model=PreviewResult)
def preview_references(payload: ReferenceCreate, db: Session = Depends(get_db)) -> PreviewResult:
    parts = parse_bibliography(payload.text)
    detector = DuplicateDetector(db)
    duplicates: list[DuplicateInfo] = []
    for index, part in enumerate(parts):
        data = part.as_dict()
        duplicate = detector.check(data)
        if duplicate:
            duplicates.append(
                DuplicateInfo(
                    index=index,
                    reference_number=data.get("reference_number"),
                    original_citation=data["original_citation"],
                    matched_id=duplicate.matched_id,
                    matched_reference_number=duplicate.matched_reference_number,
                    reason=duplicate.reason,
                )
            )
        else:
            detector.register(data, -(index + 1), data.get("reference_number"))
    return PreviewResult(
        count=len(parts),
        references=[part.as_dict() for part in parts],
        duplicates=duplicates,
    )


@router.post("/references", response_model=ImportResult, status_code=201)
def create_references(payload: ReferenceCreate, db: Session = Depends(get_db)) -> ImportResult:
    parts = parse_bibliography(payload.text)
    return _import_parsed(parts, db, payload.source_file)


@router.post("/references/upload", response_model=ImportResult, status_code=201)
async def upload_references(file: UploadFile = File(...), db: Session = Depends(get_db)) -> ImportResult:
    content = await file.read()
    try:
        text = extract_text(file.filename or "upload.txt", content)
    except UnsupportedFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read file: {exc}") from exc
    return _import_parsed(parse_bibliography(text), db, file.filename)


@router.get("/references", response_model=list[ReferenceOut])
def list_references(db: Session = Depends(get_db)) -> list[dict]:
    matches = _latest_matches(db)
    rows = db.scalars(select(Reference).order_by(Reference.id))
    return [serialize_reference(row, matches, db) for row in rows]


@router.get("/references/{reference_id}", response_model=ReferenceDetailOut)
def get_reference(reference_id: int, db: Session = Depends(get_db)) -> dict:
    reference = db.get(Reference, reference_id)
    if not reference:
        raise HTTPException(status_code=404, detail="Reference not found")
    matches = _latest_matches(db)
    data = serialize_reference(reference, matches, db)
    data["attempts"] = sorted(reference.attempts, key=lambda a: a.id, reverse=True)
    data["candidates"] = reference.candidates
    data["matches"] = sorted(reference.matches, key=lambda m: m.id, reverse=True)
    data["reviews"] = sorted(reference.reviews, key=lambda r: r.id, reverse=True)
    return data


@router.patch("/references/{reference_id}", response_model=ReferenceOut)
def update_reference(
    reference_id: int, payload: ReferenceUpdate, db: Session = Depends(get_db)
) -> dict:
    reference = db.get(Reference, reference_id)
    if not reference:
        raise HTTPException(status_code=404, detail="Reference not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(reference, key, value)
    db.commit()
    db.refresh(reference)
    return serialize_reference(reference, _latest_matches(db), db)


@router.post("/references/{reference_id}/reviews", response_model=ReviewOut, status_code=201)
def create_review(
    reference_id: int, payload: ReviewCreate, db: Session = Depends(get_db)
) -> ReviewDecision:
    reference = db.get(Reference, reference_id)
    if not reference:
        raise HTTPException(status_code=404, detail="Reference not found")
    if payload.candidate_id and not db.get(CandidateRecord, payload.candidate_id):
        raise HTTPException(status_code=404, detail="Candidate not found")
    review = ReviewDecision(
        reference_id=reference_id,
        source=payload.source,
        candidate_id=payload.candidate_id,
        decision=payload.decision,
        note=payload.note,
        reviewer=payload.reviewer,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.delete("/references/{reference_id}", status_code=204)
def delete_reference(reference_id: int, db: Session = Depends(get_db)) -> Response:
    reference = db.get(Reference, reference_id)
    if not reference:
        raise HTTPException(status_code=404, detail="Reference not found")
    db.delete(reference)
    db.commit()
    return Response(status_code=204)


@router.post("/verification/runs", response_model=RunOut, status_code=202)
async def create_run(payload: VerificationRunCreate, db: Session = Depends(get_db)) -> VerificationRun:
    try:
        return start_verification(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/verification/runs", response_model=list[RunOut])
def list_runs(db: Session = Depends(get_db)) -> list[VerificationRun]:
    return list(db.scalars(select(VerificationRun).order_by(VerificationRun.id.desc())))


@router.get("/verification/runs/{run_id}", response_model=RunOut)
def get_run(run_id: int, db: Session = Depends(get_db)) -> VerificationRun:
    run = db.get(VerificationRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Verification run not found")
    return run


@router.post("/verification/runs/{run_id}/cancel", response_model=RunOut)
def cancel_run(run_id: int, db: Session = Depends(get_db)) -> VerificationRun:
    run = db.get(VerificationRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Verification run not found")
    if not cancel_verification(run_id):
        raise HTTPException(status_code=409, detail="Run is not active")
    return run


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db)) -> DashboardStats:
    references = list(db.scalars(select(Reference)))
    matches = _latest_matches(db)
    counts = {
        "verified_in_both": 0,
        "verified_in_wsc": 0,
        "verified_in_scholar": 0,
        "not_located": 0,
        "manual_review": 0,
        "search_errors": 0,
    }
    for reference in references:
        data = serialize_reference(reference, matches, db)
        status = data["combined_status"]
        if status == "VERIFIED IN BOTH":
            counts["verified_in_both"] += 1
        elif status == "VERIFIED IN WSC":
            counts["verified_in_wsc"] += 1
        elif status in (
            "VERIFIED IN GOOGLE SCHOLAR",
            "VERIFIED IN GOOGLE SCHOLAR; WSC REVIEW",
            "VERIFIED IN GOOGLE SCHOLAR; WSC ERROR",
        ):
            counts["verified_in_scholar"] += 1
        elif status in ("NOT LOCATED IN EITHER SOURCE", "NOT LOCATED IN SEARCHED SOURCE"):
            counts["not_located"] += 1
        elif status in ("MANUAL REVIEW REQUIRED", "PARTIALLY VERIFIED"):
            counts["manual_review"] += 1
        elif status == "VERIFICATION INCOMPLETE":
            counts["search_errors"] += 1
        if "SEARCH ERROR" in (data["wsc_status"], data["scholar_status"]):
            counts["search_errors"] += 1

    latest_run = db.scalars(
        select(VerificationRun).order_by(VerificationRun.id.desc())
    ).first()
    return DashboardStats(
        total_references=len(references),
        processed_references=latest_run.processed_references if latest_run else 0,
        latest_run=latest_run,
        **counts,
    )


@router.get("/reports", response_model=ReportOut)
def get_report(db: Session = Depends(get_db)) -> ReportOut:
    return ReportOut(
        generated_at=datetime.now(timezone.utc),
        total_references=len(build_reference_rows(db)),
        references=build_reference_rows(db),
    )


@router.get("/reports/export")
def export_report_file(
    format: str = Query(default="json", pattern="^(json|csv|xlsx)$"),
    db: Session = Depends(get_db),
) -> Response:
    payload, media_type, filename = export_report(db, format)
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
