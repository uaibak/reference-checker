"""Open scholarly metadata adapters: Crossref and OpenAlex."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import SourceStatus
from app.services.source_base import (
    SearchAttemptResult,
    SourceCandidate,
    SourceSearchResult,
    read_cache,
    retry_async,
    write_cache,
)


def _year_from_crossref(item: dict[str, Any]) -> str | None:
    for key in ("published", "published-print", "published-online", "issued", "created"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            return str(parts[0][0])
    return None


def _crossref_candidate(item: dict[str, Any]) -> SourceCandidate:
    titles = item.get("title") or []
    containers = item.get("container-title") or []
    authors = []
    for author in item.get("author") or []:
        given = author.get("given") or ""
        family = author.get("family") or ""
        name = f"{given} {family}".strip() or author.get("name")
        if name:
            authors.append(name)
    return SourceCandidate(
        title=titles[0] if titles else None,
        authors=authors,
        year=_year_from_crossref(item),
        journal=containers[0] if containers else (item.get("publisher") or None),
        volume=item.get("volume"),
        issue=item.get("issue"),
        pages=item.get("page"),
        doi=item.get("DOI"),
        url=item.get("URL"),
        citation_count=item.get("is-referenced-by-count"),
        raw_record=str(item.get("abstract") or "")[:2000] or None,
    )


def _openalex_candidate(item: dict[str, Any]) -> SourceCandidate:
    authors = [
        authorship.get("author", {}).get("display_name", "")
        for authorship in item.get("authorships") or []
    ]
    location = item.get("primary_location") or {}
    source = location.get("source") or {}
    return SourceCandidate(
        title=item.get("title") or item.get("display_name"),
        authors=[author for author in authors if author],
        year=str(item.get("publication_year")) if item.get("publication_year") else None,
        journal=source.get("display_name"),
        volume=(item.get("biblio") or {}).get("volume"),
        issue=(item.get("biblio") or {}).get("issue"),
        pages=(item.get("biblio") or {}).get("first_page"),
        doi=(item.get("doi") or "").replace("https://doi.org/", "") or None,
        url=item.get("id") or item.get("doi"),
        citation_count=item.get("cited_by_count"),
        raw_record=(item.get("abstract_inverted_index") and str(item["abstract_inverted_index"])[:2000]) or None,
    )


class _BaseScholarlyAdapter:
    source = "scholarly"
    capabilities = {"doi", "exact_title", "title_author", "author_year", "journal_year"}

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def build_queries(self, reference: dict[str, Any]) -> list[tuple[str, str]]:
        queries: list[tuple[str, str]] = []
        title = (reference.get("title") or "").strip()
        first_author = (reference.get("first_author") or "").strip()
        year = (reference.get("year") or "").strip()[:4]
        journal = (reference.get("journal") or "").strip()
        doi = (reference.get("doi") or "").strip()
        if doi and "doi" in self.capabilities:
            queries.append(("doi", doi))
        if title and "exact_title" in self.capabilities:
            queries.append(("exact_title", title))
        if title and "title" in self.capabilities:
            queries.append(("title", title))
        if title and first_author and "title_author" in self.capabilities:
                queries.append(("title_author", f"{title} {first_author}"))
        if first_author and year and "author_year" in self.capabilities:
            queries.append(("author_year", f"{first_author} {year}"))
        if journal and year and "journal_year" in self.capabilities:
            queries.append(("journal_year", f"{journal} {year}"))
        return queries

    async def _fetch(self, url: str, params: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        cache_key = f"{url}?{json.dumps(params, sort_keys=True, default=str)}"
        cache_payload = read_cache(self.db, self.source, cache_key)
        if cache_payload and "data" in cache_payload:
            return cache_payload["data"]

        async def request() -> dict[str, Any]:
            async with httpx.AsyncClient(
                timeout=self.settings.request_timeout_seconds,
                headers=headers,
                follow_redirects=True,
            ) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.json()

        data, _, error = await retry_async(request)
        if error or data is None:
            raise RuntimeError(f"{self.source} request failed: {error}")
        write_cache(self.db, self.source, cache_key, {"data": data})
        await asyncio.sleep(self.settings.request_delay_seconds)
        return data

    async def search(self, reference: dict[str, Any], stop_callback=None) -> SourceSearchResult:
        result = SourceSearchResult(source=self.source)
        for strategy, query in self.build_queries(reference):
            attempt = await self._search_one(strategy, query)
            result.attempts.append(attempt)
            result.candidates.extend(attempt.candidates)
            if stop_callback and stop_callback(result.candidates):
                break
            if attempt.status == SourceStatus.FOUND and len(result.candidates) >= 5:
                break
        return result

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        raise NotImplementedError


class CrossrefAdapter(_BaseScholarlyAdapter):
    source = "crossref"
    capabilities = frozenset({"doi", "exact_title", "title_author", "author_year", "journal_year"})

    def _headers(self) -> dict[str, str]:
        mailto = self.settings.crossref_mailto
        agent = "ReferenceVerifier/0.1"
        if mailto:
            agent += f" (mailto:{mailto})"
        return {"User-Agent": agent}

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        params: dict[str, Any] = {"rows": self.settings.max_results_per_query}
        if strategy == "doi":
            url = f"{self.settings.crossref_base_url}/works/{quote(query, safe='/')}"
        else:
            url = f"{self.settings.crossref_base_url}/works"
            if strategy == "exact_title":
                params["query.title"] = query
            elif strategy == "title_author":
                title, _, author = query.rpartition(" ")
                params["query.title"] = title
                params["query.author"] = author
            elif strategy == "author_year":
                author, _, year = query.rpartition(" ")
                params["query.author"] = author
                params["filter"] = f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"
            elif strategy == "journal_year":
                journal, _, year = query.rpartition(" ")
                params["query.container-title"] = journal
                params["filter"] = f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"
            else:
                params["query"] = query

        error = None
        candidates: list[SourceCandidate] = []
        try:
            data = await self._fetch(url, params, self._headers())
            items = (data.get("message") or {}).get("items") or []
            if strategy == "doi" and items == [] and data.get("message"):
                items = [data["message"]]
            candidates = [_crossref_candidate(item) for item in items[: self.settings.max_results_per_query]]
        except Exception as exc:  # noqa: BLE001 - explicit search error
            error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=query,
            status=status,
            url=url,
            result_count=len(candidates),
            error_message=error,
            candidates=candidates,
        )


class OpenAlexAdapter(_BaseScholarlyAdapter):
    source = "openalex"
    capabilities = frozenset({"doi", "exact_title", "title_author", "author_year", "journal_year"})

    def _headers(self) -> dict[str, str]:
        mailto = self.settings.openalex_mailto
        return {"User-Agent": f"ReferenceVerifier/0.1 (mailto:{mailto or 'none'})"}

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        params: dict[str, Any] = {"per-page": self.settings.max_results_per_query}
        mailto = self.settings.openalex_mailto
        if mailto:
            params["mailto"] = mailto

        if strategy == "doi":
            url = f"{self.settings.openalex_base_url}/works/doi:{quote(query, safe='')}"
        else:
            url = f"{self.settings.openalex_base_url}/works"
            if strategy in ("exact_title", "title_author"):
                params["search"] = query
            elif strategy == "author_year":
                author, _, year = query.rpartition(" ")
                params["filter"] = (
                    f"authorships.author.display_name.search:{author},"
                    f"from_publication_date:{year}-01-01,to_publication_date:{year}-12-31"
                )
            elif strategy == "journal_year":
                journal, _, year = query.rpartition(" ")
                params["filter"] = (
                    f"primary_location.source.display_name.search:{journal},"
                    f"from_publication_date:{year}-01-01,to_publication_date:{year}-12-31"
                )
            else:
                params["search"] = query

        error = None
        candidates: list[SourceCandidate] = []
        try:
            data = await self._fetch(url, params, self._headers())
            items = data.get("results") or []
            if strategy == "doi" and items == [] and data.get("id"):
                items = [data]
            candidates = [_openalex_candidate(item) for item in items[: self.settings.max_results_per_query]]
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=query,
            status=status,
            url=url,
            result_count=len(candidates),
            error_message=error,
            candidates=candidates,
        )


def _datacite_candidate(item: dict[str, Any]) -> SourceCandidate:
    attributes = item.get("attributes") or item
    titles = attributes.get("titles") or []
    title = None
    if titles:
        first = titles[0]
        title = first.get("title") if isinstance(first, dict) else str(first)
    authors = []
    for creator in attributes.get("creators") or []:
        name = creator.get("name")
        if not name:
            name = f"{creator.get('givenName') or ''} {creator.get('familyName') or ''}".strip()
        if name:
            authors.append(name)
    return SourceCandidate(
        title=title,
        authors=authors,
        year=str(attributes["publicationYear"]) if attributes.get("publicationYear") else None,
        journal=attributes.get("publisher"),
        volume=attributes.get("volume"),
        issue=attributes.get("issue"),
        pages=attributes.get("page"),
        doi=attributes.get("doi"),
        url=attributes.get("url"),
        citation_count=attributes.get("citationCount"),
        raw_record=str(attributes.get("abstract") or "")[:2000] or None,
    )


def _semantic_scholar_candidate(item: dict[str, Any]) -> SourceCandidate:
    external_ids = item.get("externalIds") or {}
    journal = item.get("journal") or {}
    authors = [
        author.get("name", "")
        for author in item.get("authors") or []
        if author.get("name")
    ]
    paper_id = item.get("paperId")
    return SourceCandidate(
        title=item.get("title"),
        authors=authors,
        year=str(item["year"]) if item.get("year") else None,
        journal=item.get("venue") or journal.get("name"),
        volume=journal.get("volume"),
        pages=journal.get("pages"),
        doi=external_ids.get("DOI"),
        url=item.get("url") or (f"https://www.semanticscholar.org/paper/{paper_id}" if paper_id else None),
        citation_count=item.get("citationCount"),
        raw_record=str(item.get("abstract") or "")[:2000] or None,
    )


class DataCiteAdapter(_BaseScholarlyAdapter):
    source = "datacite"
    capabilities = frozenset({"doi", "exact_title", "title_author", "title"})

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": "ReferenceVerifier/0.1"}

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        params: dict[str, Any] = {}
        if strategy == "doi":
            url = f"{self.settings.datacite_base_url}/dois/{quote(query, safe='')}"
        else:
            url = f"{self.settings.datacite_base_url}/dois"
            params = {"query": query, "page[size]": self.settings.max_results_per_query}

        error = None
        candidates: list[SourceCandidate] = []
        try:
            data = await self._fetch(url, params, self._headers())
            items = data.get("data") or []
            if isinstance(items, dict):
                items = [items]
            candidates = [_datacite_candidate(item) for item in items[: self.settings.max_results_per_query]]
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=query,
            status=status,
            url=url,
            result_count=len(candidates),
            error_message=error,
            candidates=candidates,
        )


class SemanticScholarAdapter(_BaseScholarlyAdapter):
    source = "semantic_scholar"
    capabilities = frozenset({"doi", "exact_title", "title_author", "author_year"})
    fields = "paperId,title,authors,year,venue,journal,externalIds,url,citationCount,abstract"

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": "ReferenceVerifier/0.1"}
        if self.settings.semantic_scholar_api_key:
            headers["x-api-key"] = self.settings.semantic_scholar_api_key
        return headers

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        params: dict[str, Any] = {"fields": self.fields, "limit": self.settings.max_results_per_query}
        if strategy == "doi":
            url = f"{self.settings.semantic_scholar_base_url}/paper/DOI:{quote(query, safe='')}"
        elif strategy == "author_year":
            author, _, year = query.rpartition(" ")
            url = f"{self.settings.semantic_scholar_base_url}/paper/search"
            params["query"] = f"{author} {year}"
            params["year"] = year
        else:
            url = f"{self.settings.semantic_scholar_base_url}/paper/search"
            params["query"] = query

        error = None
        candidates: list[SourceCandidate] = []
        try:
            data = await self._fetch(url, params, self._headers())
            items = data.get("data") or []
            if isinstance(items, dict):
                items = [items]
            candidates = [
                _semantic_scholar_candidate(item)
                for item in items[: self.settings.max_results_per_query]
            ]
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=query,
            status=status,
            url=url,
            result_count=len(candidates),
            error_message=error,
            candidates=candidates,
        )
