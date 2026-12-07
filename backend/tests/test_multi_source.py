from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.adapters.registry import list_sources, source_keys
from app.api.routes import _latest_matches, _latest_run_sources, serialize_reference
from app.database import Base
from app.models import CandidateRecord, MatchResult, Reference, SearchAttempt, VerificationRun
from app.services.report_service import build_reference_rows
from app.adapters.scholarly import (
    CrossrefAdapter,
    _crossref_candidate,
    _datacite_candidate,
    _openalex_candidate,
    _semantic_scholar_candidate,
)
from app.main import app
from app.services.matching_engine import combined_status_many
from app.services.source_base import SourceStatus


def test_registry_lists_builtin_sources():
    assert set(source_keys()) == {"wsc", "scholar", "crossref", "openalex", "datacite", "semantic_scholar"}
    sources = {item["key"]: item for item in list_sources()}
    assert sources["crossref"]["configured"] is True
    assert sources["openalex"]["requires_key"] is False
    assert "doi" in sources["crossref"]["capabilities"]
    assert "journal_year" in sources["wsc"]["capabilities"]
    assert "doi" not in sources["wsc"]["capabilities"]
    assert "doi" in sources["datacite"]["capabilities"]
    assert sources["semantic_scholar"]["default_selected"] is False


def test_combined_status_many_is_generic():
    assert combined_status_many({"wsc": SourceStatus.FOUND, "scholar": SourceStatus.FOUND}) == "VERIFIED IN BOTH"
    assert combined_status_many({"crossref": SourceStatus.FOUND, "wsc": SourceStatus.NOT_FOUND}) == "VERIFIED IN CROSSREF"
    assert combined_status_many({"crossref": SourceStatus.FOUND, "openalex": SourceStatus.FOUND}) == "VERIFIED IN ALL SELECTED SOURCES"
    assert combined_status_many({"crossref": SourceStatus.SEARCH_ERROR}) == "VERIFICATION INCOMPLETE"
    assert combined_status_many({"crossref": SourceStatus.NOT_FOUND, "openalex": SourceStatus.NOT_FOUND}) == "NOT LOCATED IN SELECTED SOURCES"


def test_scholarly_candidate_parsers():
    crossref = _crossref_candidate(
        {
            "title": ["Spider Phylogenomics"],
            "author": [{"given": "N", "family": "Garrison"}],
            "published": {"date-parts": [[2016]]},
            "container-title": ["PeerJ"],
            "volume": "4",
            "page": "e1719",
            "DOI": "10.7717/peerj.1719",
            "URL": "https://doi.org/10.7717/peerj.1719",
            "is-referenced-by-count": 12,
        }
    )
    assert crossref.title == "Spider Phylogenomics"
    assert crossref.year == "2016"
    assert crossref.authors == ["N Garrison"]

    openalex = _openalex_candidate(
        {
            "title": "Spider Phylogenomics",
            "authorships": [{"author": {"display_name": "N Garrison"}}],
            "publication_year": 2016,
            "primary_location": {"source": {"display_name": "PeerJ"}},
            "doi": "https://doi.org/10.7717/peerj.1719",
            "id": "https://openalex.org/W123",
            "cited_by_count": 15,
        }
    )
    assert openalex.title == "Spider Phylogenomics"
    assert openalex.doi == "10.7717/peerj.1719"
    assert openalex.citation_count == 15


def test_new_source_candidate_parsers():
    datacite = _datacite_candidate(
        {
            "attributes": {
                "titles": [{"title": "Open Spider Dataset"}],
                "creators": [{"name": "A. Author"}, {"givenName": "B", "familyName": "Writer"}],
                "publicationYear": 2024,
                "publisher": "Zenodo",
                "doi": "10.5281/zenodo.123",
                "url": "https://doi.org/10.5281/zenodo.123",
                "citationCount": 7,
            }
        }
    )
    assert datacite.title == "Open Spider Dataset"
    assert datacite.authors == ["A. Author", "B Writer"]
    assert datacite.year == "2024"
    assert datacite.doi == "10.5281/zenodo.123"

    semantic = _semantic_scholar_candidate(
        {
            "paperId": "abc123",
            "title": "Spider Phylogenomics",
            "authors": [{"name": "N Garrison"}],
            "year": 2016,
            "venue": "PeerJ",
            "externalIds": {"DOI": "10.7717/peerj.1719"},
            "citationCount": 42,
            "url": "https://www.semanticscholar.org/paper/abc123",
        }
    )
    assert semantic.title == "Spider Phylogenomics"
    assert semantic.doi == "10.7717/peerj.1719"
    assert semantic.citation_count == 42


def test_query_planning_respects_capabilities():
    adapter = CrossrefAdapter(None)
    queries = adapter.build_queries(
        {
            "title": "Spider Phylogenomics",
            "first_author": "Garrison",
            "year": "2016",
            "journal": "PeerJ",
            "doi": "10.7717/peerj.1719",
        }
    )
    strategies = {strategy for strategy, _ in queries}
    assert strategies == {"doi", "exact_title", "title_author", "author_year", "journal_year"}
    assert adapter.capabilities.issuperset(strategies)


def test_sources_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/sources")
        assert response.status_code == 200
        keys = {item["key"] for item in response.json()}
        assert {"wsc", "scholar", "crossref", "openalex"}.issubset(keys)


def test_serialization_uses_latest_run_sources_only():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    reference = Reference(
        original_citation="1. Author (2020). Title. Journal 1: 1-2.",
        parsing_confidence=1.0,
        needs_review=False,
    )
    db.add(reference)
    db.flush()

    old_run = VerificationRun(
        status="COMPLETED", sources=["wsc", "scholar"], references=[reference],
        total_references=1, processed_references=1,
    )
    db.add(old_run)
    db.flush()
    db.add_all([
        MatchResult(run_id=old_run.id, reference_id=reference.id, source=source, source_status="FOUND")
        for source in ("wsc", "scholar")
    ])

    new_run = VerificationRun(
        status="COMPLETED", sources=["crossref", "openalex"], references=[reference],
        total_references=1, processed_references=1,
    )
    db.add(new_run)
    db.flush()
    db.add_all([
        MatchResult(run_id=new_run.id, reference_id=reference.id, source=source, source_status="FOUND")
        for source in ("crossref", "openalex")
    ])
    db.commit()

    data = serialize_reference(
        reference, _latest_matches(db), db, _latest_run_sources(db)
    )
    assert set(data["source_results"]) == {"crossref", "openalex"}
    assert data["combined_status"] == "VERIFIED IN ALL SELECTED SOURCES"
    assert data["wsc_status"] == "NOT SEARCHED"
    db.close()


def test_report_uses_latest_run_evidence_and_dynamic_source_columns():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    reference = Reference(
        original_citation="1. Author (2020). Title. Journal 1: 1-2.",
        parsing_confidence=1.0,
        needs_review=False,
    )
    db.add(reference)
    db.flush()

    old_run = VerificationRun(
        status="COMPLETED", sources=["wsc"], references=[reference],
        total_references=1, processed_references=1,
    )
    db.add(old_run)
    db.flush()
    old_attempt = SearchAttempt(
        run_id=old_run.id, reference_id=reference.id, source="wsc",
        strategy="exact_title", query="old query", status="SEARCH_ERROR",
        error_message="old error", result_count=0,
    )
    db.add(old_attempt)
    db.flush()
    db.add(CandidateRecord(
        attempt_id=old_attempt.id, run_id=old_run.id, reference_id=reference.id,
        source="wsc", url="https://old.invalid/record",
    ))

    new_run = VerificationRun(
        status="COMPLETED", sources=["datacite"], references=[reference],
        total_references=1, processed_references=1,
    )
    db.add(new_run)
    db.flush()
    new_attempt = SearchAttempt(
        run_id=new_run.id, reference_id=reference.id, source="datacite",
        strategy="doi", query="new query", status="FOUND", result_count=1,
    )
    db.add(new_attempt)
    db.flush()
    db.add(CandidateRecord(
        attempt_id=new_attempt.id, run_id=new_run.id, reference_id=reference.id,
        source="datacite", url="https://new.invalid/record",
    ))
    db.commit()

    row = build_reference_rows(db)[0]
    assert "https://new.invalid/record" in row["candidate_urls"]
    assert "https://old.invalid/record" not in row["candidate_urls"]
    assert "new query" in row["search_queries"]
    assert "old query" not in row["search_queries"]
    assert "datacite_status" in row
    assert row["datacite_status"] == "NOT SEARCHED"
    db.close()
