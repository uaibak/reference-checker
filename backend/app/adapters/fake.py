"""Deterministic fake adapter for orchestration tests and local smoke runs."""

from __future__ import annotations

from app.services.source_base import SearchAttemptResult, SourceCandidate, SourceSearchResult


class FakeSourceAdapter:
    def __init__(self, source: str):
        self.source = source

    async def search(self, reference: dict, stop_callback=None) -> SourceSearchResult:
        candidate = SourceCandidate(
            title=reference.get("title"),
            authors=list(reference.get("authors") or []),
            year=reference.get("year"),
            journal=reference.get("journal"),
            doi=reference.get("doi"),
            url=f"https://example.invalid/{self.source}",
            raw_record="Deterministic fake candidate",
        )
        attempt = SearchAttemptResult(
            strategy="fake",
            query=reference.get("title") or reference.get("original_citation") or "",
            status="FOUND",
            url=candidate.url,
            result_count=1,
            candidates=[candidate],
        )
        return SourceSearchResult(source=self.source, attempts=[attempt], candidates=[candidate])
