"""Google Scholar client with compliant access modes.

By default no direct automated access is attempted. Results are obtained only
from an authorized provider (SerpAPI or Serper) when a key is configured.
Direct browser access is opt-in, stops on CAPTCHA/unusual-traffic signals, and
never attempts to evade bot detection, authentication or rate limits.
"""

from __future__ import annotations

import asyncio
import re
from typing import Callable
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import SourceStatus
from app.services.reference_parser import parse_author_list
from app.services.source_base import (
    SourceCandidate,
    SourceSearchResult,
    SearchAttemptResult,
    read_cache,
    write_cache,
)

StopCallback = Callable[[list[SourceCandidate]], bool]
BOT_SIGNALS = (
    "captcha",
    "not a robot",
    "unusual traffic",
    "automated queries",
    "@not-a-bot",
)
YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2}|21\d{2})[a-z]?\b")


class ScholarAccessError(RuntimeError):
    pass


class GoogleScholarClient:
    source = "scholar"
    capabilities = frozenset(
        {"exact_title", "title_author", "author_year", "doi", "citation"}
    )

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def build_queries(self, reference: dict) -> list[tuple[str, str]]:
        queries: list[tuple[str, str]] = []
        title = (reference.get("title") or "").strip()
        first_author = (reference.get("first_author") or "").strip()
        year = re.sub(r"[^0-9]", "", reference.get("year") or "")[:4]
        doi = (reference.get("doi") or "").strip()

        if title and "exact_title" in self.capabilities:
            queries.append(("exact_title", f'"{title}"'))
            if first_author and "title_author" in self.capabilities:
                queries.append(("title_author", f'"{title}" {first_author}'))
        if first_author and year and "author_year" in self.capabilities:
            queries.append(("author_year", f'"{first_author}" {year}'))
        if doi and "doi" in self.capabilities:
            queries.append(("doi", doi))
        if not queries and "citation" in self.capabilities:
            queries.append(("citation", " ".join(str(reference.get("original_citation") or "").split())[:250]))
        return queries

    def configuration_error(self) -> str:
        provider = self.settings.scholar_provider.lower()
        if provider == "none":
            return (
                "Google Scholar verification is not configured. Set SCHOLAR_PROVIDER=serpapi or "
                "serper with an API key, or explicitly opt in to SCHOLAR_PROVIDER=direct with "
                "SCHOLAR_ALLOW_DIRECT_BROWSER=true where permitted."
            )
        if provider in ("serpapi", "serper") and not self.settings.scholar_api_key:
            return f"Google Scholar provider '{provider}' requires SCHOLAR_API_KEY."
        if provider == "direct" and not self.settings.scholar_allow_direct_browser:
            return (
                "Direct Google Scholar browser access is disabled. Enable it only where permitted "
                "by the site's terms and your institution's policy."
            )
        if provider not in ("none", "serpapi", "serper", "direct"):
            return f"Unsupported SCHOLAR_PROVIDER '{provider}'."
        return ""

    def _parse_publication_info(self, summary: str | None) -> tuple[list[str], str | None, str | None]:
        if not summary:
            return [], None, None
        parts = [
            p.strip()
            for p in re.split(r"\s+-\s+|\s*[•·]\s*|\s*…\s*", summary)
            if p.strip()
        ]
        authors_text = parts[0] if parts else ""
        authors = parse_author_list(authors_text) if authors_text else []
        year = None
        for part in parts:
            match = YEAR_RE.search(part)
            if match:
                year = match.group(0)
                break
        journal_parts: list[str] = []
        for part in parts[1:]:
            cleaned = YEAR_RE.sub("", part).strip(" ,;:-")
            if not cleaned or re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cleaned):
                continue
            journal_parts.append(cleaned)
        journal = ", ".join(journal_parts) if journal_parts else None
        return authors, journal, year

    def _parse_provider_item(self, item: dict) -> SourceCandidate:
        summary = None
        info = item.get("publication_info") or item.get("publicationInfo") or {}
        if isinstance(info, dict):
            summary = info.get("summary") or info.get("publication_info") or info.get("title")
            raw_authors = info.get("authors")
            authors = (
                [a.get("name", "") for a in raw_authors if isinstance(a, dict) and a.get("name")]
                if isinstance(raw_authors, list)
                else []
            )
        else:
            summary = str(info)
            authors = []
        if not authors:
            authors, _, _ = self._parse_publication_info(summary)
        parsed_authors, journal, year = self._parse_publication_info(summary)
        if parsed_authors and not authors:
            authors = parsed_authors
        if not year:
            year_match = YEAR_RE.search(str(item.get("snippet") or ""))
            year = year_match.group(0) if year_match else None

        cited_by = item.get("inline_links", {}).get("cited_by", {}) if isinstance(item.get("inline_links"), dict) else {}
        citation_count = cited_by.get("total") if isinstance(cited_by, dict) else None
        if citation_count is None:
            citation_count = item.get("cited_by_count") or item.get("citations")

        return SourceCandidate(
            title=(item.get("title") or "").strip() or None,
            authors=authors,
            year=year,
            journal=journal,
            url=item.get("link") or item.get("url"),
            citation_count=int(citation_count) if str(citation_count or "").isdigit() else None,
            raw_record=str(item.get("snippet") or summary or "")[:2000] or None,
        )

    async def _request_provider(self, query: str) -> tuple[list[dict], str | None, int]:
        provider = self.settings.scholar_provider.lower()
        key = self.settings.scholar_api_key or ""

        if provider == "serpapi":
            url = self.settings.scholar_api_url or "https://serpapi.com/search.json"
            params = {
                "engine": "google_scholar",
                "q": query,
                "api_key": key,
                "hl": self.settings.scholar_language,
                "gl": self.settings.scholar_country,
            }
            async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
            if data.get("error"):
                raise ScholarAccessError(str(data["error"]))
            return data.get("organic_results", [])[: self.settings.max_results_per_query], url, 0

        if provider == "serper":
            url = self.settings.scholar_api_url or "https://google.serper.dev/scholar"
            async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds) as client:
                response = await client.post(
                    url,
                    headers={"X-API-KEY": key, "Content-Type": "application/json"},
                    json={"q": query, "num": self.settings.max_results_per_query},
                )
                response.raise_for_status()
                data = response.json()
            return data.get("scholar", [])[: self.settings.max_results_per_query], url, 0

        raise ScholarAccessError(self.configuration_error() or "No authorized Scholar provider configured")

    def _is_bot_page(self, text: str) -> bool:
        lowered = text.lower()
        return any(signal in lowered for signal in BOT_SIGNALS)

    async def _request_direct(self, query: str) -> tuple[str, str, int]:
        from playwright.async_api import async_playwright

        url = "https://scholar.google.com/scholar?" + urlencode(
            {
                "q": query,
                "hl": self.settings.scholar_language,
                "gl": self.settings.scholar_country,
            }
        )
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                await page.goto(url, timeout=self.settings.request_timeout_seconds * 1000)
                await page.wait_for_load_state("domcontentloaded")
                if await page.locator("#captcha-form").count():
                    raise ScholarAccessError("Google Scholar presented a CAPTCHA; access stopped.")
                content = await page.content()
                if self._is_bot_page(content):
                    raise ScholarAccessError(
                        "Google Scholar returned an automated-traffic notice; access stopped."
                    )
                return content, url, 0
            finally:
                await browser.close()

    def _parse_direct_results(self, html: str, request_url: str) -> list[SourceCandidate]:
        soup = BeautifulSoup(html, "html.parser")
        candidates: list[SourceCandidate] = []
        for item in soup.select(".gs_r.gs_or.gs_scl, .gs_ri"):
            title_node = item.select_one("h3.gs_rt")
            if not title_node:
                continue
            link_node = title_node.select_one("a[href]")
            meta = item.select_one(".gs_a")
            meta_text = meta.get_text(" - ", strip=True) if meta else ""
            authors, journal, year = self._parse_publication_info(meta_text)
            cited = 0
            for anchor in item.select(".gs_fl a"):
                match = re.search(r"Cited by (\d+)", anchor.get_text(" ", strip=True))
                if match:
                    cited = int(match.group(1))
                    break
            candidates.append(
                SourceCandidate(
                    title=title_node.get_text(" ", strip=True) or None,
                    authors=authors,
                    year=year,
                    journal=journal,
                    url=link_node["href"] if link_node else request_url,
                    citation_count=cited or None,
                    raw_record=item.get_text(" ", strip=True)[:2000],
                )
            )
        return candidates[: self.settings.max_results_per_query]

    async def _search_one(self, strategy: str, query: str) -> SearchAttemptResult:
        cache_key = f"{self.settings.scholar_provider}:{query}"
        cached = read_cache(self.db, self.source, cache_key)
        error = None
        retries_total = 0
        candidates: list[SourceCandidate] = []
        request_url = None
        excerpt = None

        if cached and "items" in cached:
            candidates = [SourceCandidate(**item) for item in cached["items"]]
            request_url = cached.get("url")
        else:
            misconfigured = self.configuration_error()
            if misconfigured:
                return SearchAttemptResult(
                    strategy=strategy,
                    query=query,
                    status=SourceStatus.SEARCH_ERROR,
                    error_message=misconfigured,
                )
            try:
                if self.settings.scholar_provider.lower() == "direct":
                    html, request_url, retries_total = await self._request_direct(query)
                    candidates = self._parse_direct_results(html, request_url)
                    excerpt = html[:1000]
                else:
                    items, request_url, retries_total = await self._request_provider(query)
                    candidates = [self._parse_provider_item(item) for item in items]
                    excerpt = str(items[:1])[:1000]
                write_cache(
                    self.db,
                    self.source,
                    cache_key,
                    {"items": [c.as_dict() for c in candidates], "url": request_url},
                )
                await asyncio.sleep(self.settings.request_delay_seconds)
            except Exception as exc:  # noqa: BLE001 - reported as SEARCH ERROR
                error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=query,
            status=status,
            url=request_url,
            result_count=len(candidates),
            error_message=error,
            retries=retries_total,
            raw_excerpt=excerpt,
            candidates=candidates[: self.settings.max_results_per_query],
        )

    async def search(
        self, reference: dict, stop_callback: StopCallback | None = None
    ) -> SourceSearchResult:
        result = SourceSearchResult(source=self.source)
        for strategy, query in self.build_queries(reference):
            attempt = await self._search_one(strategy, query)
            result.attempts.append(attempt)
            result.candidates.extend(attempt.candidates)
            if stop_callback and stop_callback(result.candidates):
                break
            if attempt.status == SourceStatus.SEARCH_ERROR and self.configuration_error():
                break
        return result
