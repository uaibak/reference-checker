import asyncio

from app.adapters.factory import get_adapter
from app.adapters.replay import ReplayScholarAdapter, ReplayWSCAdapter
from app.config import get_settings
from app.database import SessionLocal, init_db


REFERENCE = {
    "title": "A total evidence phylogenetic analysis of the spider family Linyphiidae (Araneae, Araneoidea)",
    "authors": ["Silva-Moreira T", "Kulkarni S", "Hormiga G"],
    "first_author": "Silva-Moreira",
    "year": "2025",
    "journal": "Zootaxa",
    "doi": None,
}


def test_factory_selects_replay_adapters(monkeypatch):
    monkeypatch.setenv("SOURCE_MODE", "replay")
    get_settings.cache_clear()
    try:
        assert isinstance(get_adapter("wsc", None), ReplayWSCAdapter)
        assert isinstance(get_adapter("scholar", None), ReplayScholarAdapter)
    finally:
        get_settings.cache_clear()


def test_replay_adapters_return_recorded_candidates(monkeypatch):
    monkeypatch.setenv("SOURCE_MODE", "replay")
    monkeypatch.setenv("SCHOLAR_PROVIDER", "serpapi")
    get_settings.cache_clear()
    init_db()
    db = SessionLocal()
    try:
        for source in ("wsc", "scholar"):
            result = asyncio.run(get_adapter(source, db).search(REFERENCE))
            assert result.status == "FOUND"
            assert result.attempts[0].status == "FOUND"
            assert result.candidates
            assert any(candidate.title for candidate in result.candidates)
    finally:
        db.close()
        get_settings.cache_clear()
