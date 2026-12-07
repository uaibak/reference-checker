"""Dual-source candidate evaluation and combined verification classification."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

from app.config import get_settings
from app.models import CombinedStatus, SourceStatus
from app.services.confidence_calibration import calibrate_confidence
from app.services.reference_parser import (
    DOI_RE,
    first_author_surname,
    normalize_doi,
    normalize_text,
)


@dataclass
class CandidateEvaluation:
    candidate: dict[str, Any]
    title_similarity: float = 0.0
    author_similarity: float = 0.0
    journal_similarity: float = 0.0
    year_match: bool = False
    doi_match: bool = False
    confidence: float = 0.0
    raw_confidence: float = 0.0
    status: str = "WEAK"
    evidence: list[dict[str, Any]] = field(default_factory=list)
    differences: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate": self.candidate,
            "title_similarity": self.title_similarity,
            "author_similarity": self.author_similarity,
            "journal_similarity": self.journal_similarity,
            "year_match": self.year_match,
            "doi_match": self.doi_match,
            "confidence": self.confidence,
            "raw_confidence": self.raw_confidence,
            "status": self.status,
            "evidence": self.evidence,
            "differences": self.differences,
        }


def _similarity(left: str | None, right: str | None) -> float:
    a, b = normalize_text(left), normalize_text(right)
    if not a or not b:
        return 0.0
    return round(
        max(
            fuzz.ratio(a, b),
            fuzz.token_sort_ratio(a, b),
            fuzz.token_set_ratio(a, b),
        ),
        2,
    )


def _surnames(authors: list[str]) -> list[str]:
    return [
        name
        for author in authors
        if (name := first_author_surname([str(author)]))
    ]


def _author_similarity(reference_authors: list[str], candidate_authors: list[str]) -> float:
    ref, cand = _surnames(reference_authors), _surnames(candidate_authors)
    if not ref or not cand:
        return 0.0
    joined_ref, joined_cand = " ".join(ref), " ".join(cand)
    overlap = len(set(ref) & set(cand)) / max(len(set(ref) | set(cand)), 1)
    score = max(
        fuzz.token_sort_ratio(joined_ref, joined_cand),
        fuzz.token_set_ratio(joined_ref, joined_cand),
        overlap * 100,
    )
    return round(float(score), 2)


def _extract_doi(candidate: dict[str, Any]) -> str | None:
    doi = normalize_doi(candidate.get("doi"))
    if doi:
        return doi
    raw = str(candidate.get("raw_record") or "")
    match = DOI_RE.search(raw)
    return normalize_doi(match.group(0)) if match else None


def _year_value(value: str | None) -> int | None:
    match = re.search(r"(1[5-9]\d{2}|20\d{2}|21\d{2})", str(value or ""))
    return int(match.group(1)) if match else None


def evaluate_candidate(reference: dict[str, Any], candidate: dict[str, Any]) -> CandidateEvaluation:
    settings = get_settings()
    evaluation = CandidateEvaluation(candidate=candidate)

    ref_title = reference.get("title")
    cand_title = candidate.get("title")
    evaluation.title_similarity = _similarity(ref_title, cand_title)
    evaluation.author_similarity = _author_similarity(
        list(reference.get("authors") or []), list(candidate.get("authors") or [])
    )
    evaluation.journal_similarity = _similarity(reference.get("journal"), candidate.get("journal"))

    ref_year, cand_year = _year_value(reference.get("year")), _year_value(candidate.get("year"))
    evaluation.year_match = bool(ref_year and cand_year and abs(ref_year - cand_year) <= 1)

    ref_doi = normalize_doi(reference.get("doi"))
    cand_doi = _extract_doi(candidate)
    evaluation.doi_match = bool(ref_doi and cand_doi and ref_doi == cand_doi)

    for field_name, ref_value, cand_value in (
        ("title", ref_title, cand_title),
        ("authors", ", ".join(reference.get("authors") or []), ", ".join(candidate.get("authors") or [])),
        ("year", reference.get("year"), candidate.get("year")),
        ("journal", reference.get("journal"), candidate.get("journal")),
        ("doi", ref_doi, cand_doi),
    ):
        evaluation.evidence.append(
            {
                "field": field_name,
                "submitted": ref_value,
                "retrieved": cand_value,
            }
        )
        if ref_value and cand_value and field_name != "doi" and str(ref_value) != str(cand_value):
            if field_name == "year" and evaluation.year_match:
                continue
            evaluation.differences.append(f"{field_name}: submitted '{ref_value}', retrieved '{cand_value}'")
        if ref_value and not cand_value:
            evaluation.differences.append(f"{field_name}: not present in retrieved record")

    if ref_doi and cand_doi and not evaluation.doi_match:
        evaluation.differences.append("DOI conflict between submitted and retrieved record")

    ts = evaluation.title_similarity
    au = evaluation.author_similarity
    doi_hit = evaluation.doi_match

    if doi_hit and ts >= settings.title_possible:
        if (
            reference.get("authors")
            and candidate.get("authors")
            and au < 50
        ):
            evaluation.status = SourceStatus.MANUAL_REVIEW
            evaluation.confidence = round(ts / 100, 2)
        else:
            evaluation.status = SourceStatus.FOUND
            evaluation.confidence = min(1.0, 0.9 + ts / 1000)
    elif ts >= settings.title_very_strong and au >= 80:
        evaluation.status = SourceStatus.FOUND
        evaluation.confidence = round(min(1.0, ts / 100 * 0.7 + au / 100 * 0.3), 2)
    elif ts >= settings.title_strong and au >= 70 and evaluation.year_match:
        evaluation.status = SourceStatus.FOUND
        evaluation.confidence = round(min(1.0, ts / 100 * 0.6 + au / 100 * 0.25 + 0.15), 2)
    elif ts >= settings.title_strong and (au >= 50 or evaluation.year_match):
        evaluation.status = SourceStatus.POSSIBLE_MATCH
        evaluation.confidence = round(ts / 100 * 0.7 + au / 100 * 0.3, 2)
    elif ts >= settings.title_possible and (au >= 40 or evaluation.year_match):
        evaluation.status = SourceStatus.POSSIBLE_MATCH
        evaluation.confidence = round(ts / 100 * 0.6 + au / 100 * 0.25 + (0.15 if evaluation.year_match else 0), 2)
    else:
        evaluation.status = "WEAK"
        evaluation.confidence = round(ts / 100 * 0.6 + au / 100 * 0.4, 2)

    if ts >= settings.title_strong and (
        (ref_doi and cand_doi and not doi_hit) or (ref_year and cand_year and not evaluation.year_match)
    ):
        evaluation.status = SourceStatus.MANUAL_REVIEW

    evaluation.raw_confidence = evaluation.confidence
    evaluation.confidence = round(calibrate_confidence(evaluation.confidence), 4)
    return evaluation


def select_best(reference: dict[str, Any], candidates: list[dict[str, Any]]) -> list[CandidateEvaluation]:
    evaluations = [evaluate_candidate(reference, candidate) for candidate in candidates]
    priority = {
        SourceStatus.FOUND: 0,
        SourceStatus.MANUAL_REVIEW: 1,
        SourceStatus.POSSIBLE_MATCH: 2,
        "WEAK": 3,
    }
    evaluations.sort(key=lambda item: (priority[item.status], -item.confidence, -item.title_similarity))
    return evaluations


def source_status(evaluations: list[CandidateEvaluation], search_status: str) -> str:
    if search_status == SourceStatus.SEARCH_ERROR:
        return SourceStatus.SEARCH_ERROR
    if any(e.status == SourceStatus.FOUND for e in evaluations):
        return SourceStatus.FOUND
    if any(e.status == SourceStatus.MANUAL_REVIEW for e in evaluations):
        return SourceStatus.MANUAL_REVIEW
    if any(e.status == SourceStatus.POSSIBLE_MATCH for e in evaluations):
        return SourceStatus.POSSIBLE_MATCH
    return SourceStatus.NOT_FOUND if not evaluations else SourceStatus.MANUAL_REVIEW


def combined_status(wsc_status: str, scholar_status: str) -> str:
    """Classify using the dual-source matrix. Errors are never negative results."""
    found = SourceStatus.FOUND
    not_found = SourceStatus.NOT_FOUND
    possible = SourceStatus.POSSIBLE_MATCH
    error = SourceStatus.SEARCH_ERROR
    review = SourceStatus.MANUAL_REVIEW

    if wsc_status == found and scholar_status == found:
        return CombinedStatus.VERIFIED_IN_BOTH
    skipped = SourceStatus.SKIPPED
    if wsc_status == found and scholar_status in (not_found, possible, review, skipped):
        return CombinedStatus.VERIFIED_IN_WSC
    if scholar_status == found and wsc_status in (not_found, review, skipped):
        return CombinedStatus.VERIFIED_IN_SCHOLAR
    if scholar_status == found and wsc_status == possible:
        return CombinedStatus.VERIFIED_IN_SCHOLAR_WSC_REVIEW
    if wsc_status == found and scholar_status == error:
        return CombinedStatus.VERIFIED_IN_WSC_SCHOLAR_ERROR
    if scholar_status == found and wsc_status == error:
        return CombinedStatus.VERIFIED_IN_SCHOLAR_WSC_ERROR
    if error in (wsc_status, scholar_status):
        return CombinedStatus.VERIFICATION_INCOMPLETE
    if wsc_status == not_found and scholar_status == not_found:
        return CombinedStatus.NOT_LOCATED
    if wsc_status == not_found and scholar_status == skipped:
        return CombinedStatus.NOT_LOCATED_IN_SEARCHED
    if scholar_status == not_found and wsc_status == skipped:
        return CombinedStatus.NOT_LOCATED_IN_SEARCHED
    if possible in (wsc_status, scholar_status) or review in (wsc_status, scholar_status):
        return CombinedStatus.MANUAL_REVIEW_REQUIRED
    return CombinedStatus.PARTIAL


def combined_status_many(statuses: dict[str, str]) -> str:
    """Generalize the status matrix to any number of selected sources."""
    if set(statuses) == {"wsc", "scholar"}:
        return combined_status(statuses["wsc"], statuses["scholar"])

    values = list(statuses.values()) or [SourceStatus.SKIPPED]
    found = [source for source, status in statuses.items() if status == SourceStatus.FOUND]
    if found:
        if len(found) == len(statuses):
            return "VERIFIED IN ALL SELECTED SOURCES"
        if len(found) == 1:
            label = "GOOGLE SCHOLAR" if found[0] == "scholar" else found[0].upper()
            return f"VERIFIED IN {label}"
        return f"VERIFIED IN {len(found)} SOURCES"

    if SourceStatus.SEARCH_ERROR in values:
        return CombinedStatus.VERIFICATION_INCOMPLETE
    if SourceStatus.MANUAL_REVIEW in values or SourceStatus.POSSIBLE_MATCH in values:
        return CombinedStatus.MANUAL_REVIEW_REQUIRED
    if all(status == SourceStatus.NOT_FOUND for status in values):
        return "NOT LOCATED IN SELECTED SOURCES"
    return CombinedStatus.PARTIAL
