from app.models import CombinedStatus, SourceStatus
from app.services.matching_engine import (
    combined_status,
    evaluate_candidate,
    select_best,
    source_status,
)


def reference():
    return {
        "title": "The hitherto unknown female of Araniella maasdorpi (Araneae, Araneidae)",
        "authors": ["Zehbi, N.", "Yousuf, M."],
        "first_author": "Zehbi",
        "year": "2027",
        "journal": "Indian Journal of Entomology",
        "doi": "10.55446/IJE.2026.4243",
    }


def candidate(**overrides):
    record = {
        "title": "The hitherto unknown female of Araniella maasdorpi (Araneae: Araneidae)",
        "authors": ["Zehbi, N.", "Yousuf, M."],
        "year": "2027",
        "journal": "Indian Journal of Entomology",
        "doi": "10.55446/IJE.2026.4243",
        "url": "https://wsc.nmbe.ch/refincluded/19436",
        "raw_record": "Zehbi & Yousuf 2027",
    }
    record.update(overrides)
    return record


def test_exact_doi_and_title_is_found():
    evaluation = evaluate_candidate(reference(), candidate())
    assert evaluation.doi_match is True
    assert evaluation.title_similarity >= 95
    assert evaluation.status == SourceStatus.FOUND
    assert evaluation.confidence >= 0.9


def test_title_with_different_authors_is_not_found_automatically():
    evaluation = evaluate_candidate(reference(), candidate(authors=["Other, A."]))
    assert evaluation.status in (SourceStatus.MANUAL_REVIEW, SourceStatus.POSSIBLE_MATCH, "WEAK")
    assert evaluation.status != SourceStatus.FOUND


def test_conflicting_doi_triggers_manual_review():
    evaluation = evaluate_candidate(reference(), candidate(doi="10.9999/different"))
    assert evaluation.status == SourceStatus.MANUAL_REVIEW
    assert any("DOI conflict" in item for item in evaluation.differences)


def test_select_best_orders_candidates():
    evaluations = select_best(
        reference(),
        [candidate(title="Unrelated paper"), candidate()],
    )
    assert evaluations[0].status == SourceStatus.FOUND
    assert evaluations[0].title_similarity > evaluations[-1].title_similarity


def test_source_status_uses_candidate_evidence():
    assert source_status([evaluate_candidate(reference(), candidate())], SourceStatus.FOUND) == SourceStatus.FOUND
    assert source_status([], SourceStatus.NOT_FOUND) == SourceStatus.NOT_FOUND
    assert source_status([], SourceStatus.SEARCH_ERROR) == SourceStatus.SEARCH_ERROR


def test_combined_status_matrix():
    found = SourceStatus.FOUND
    missing = SourceStatus.NOT_FOUND
    possible = SourceStatus.POSSIBLE_MATCH
    error = SourceStatus.SEARCH_ERROR
    assert combined_status(found, found) == CombinedStatus.VERIFIED_IN_BOTH
    assert combined_status(found, missing) == CombinedStatus.VERIFIED_IN_WSC
    assert combined_status(missing, found) == CombinedStatus.VERIFIED_IN_SCHOLAR
    assert combined_status(possible, found) == CombinedStatus.VERIFIED_IN_SCHOLAR_WSC_REVIEW
    assert combined_status(found, error) == CombinedStatus.VERIFIED_IN_WSC_SCHOLAR_ERROR
    assert combined_status(missing, missing) == CombinedStatus.NOT_LOCATED
    assert combined_status(error, error) == CombinedStatus.VERIFICATION_INCOMPLETE
    assert combined_status(possible, possible) == CombinedStatus.MANUAL_REVIEW_REQUIRED
    assert combined_status(missing, error) == CombinedStatus.VERIFICATION_INCOMPLETE
    assert combined_status(error, found) == CombinedStatus.VERIFIED_IN_SCHOLAR_WSC_ERROR
    assert combined_status(missing, SourceStatus.SKIPPED) == CombinedStatus.NOT_LOCATED_IN_SEARCHED
    assert combined_status(SourceStatus.SKIPPED, found) == CombinedStatus.VERIFIED_IN_SCHOLAR
