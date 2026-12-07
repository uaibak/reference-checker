"""World Spider Catalog bibliography client.

Investigation (2026-12): the WSC REST API is taxonomy-only and requires a
membership key; bibliography search is a server-rendered GET form at
``/bibliography/search`` with fields ``bAuthors``, ``bTitle``,
``bTaxonIncluded``, ``bYear`` and ``bPublisher``. Results are ``<p>`` blocks
with a ``refincluded/{id}`` link. robots.txt permits all paths.
"""

from __future__ import annotations

import asyncio
import re
from typing import Callable
from urllib.parse import urlencode, urljoin

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import SourceStatus
from app.services.reference_parser import normalize_text, parse_author_list
from app.services.source_base import (
    SourceCandidate,
    SourceSearchResult,
    SearchAttemptResult,
    read_cache,
    retry_async,
    write_cache,
)

StopCallback = Callable[[list[SourceCandidate]], bool]


class WSCClient:
    source = "wsc"
    capabilities = frozenset(
        {"exact_title", "normalized_title", "partial_title", "author_year", "author", "journal_year"}
    )

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def build_queries(self, reference: dict) -> list[tuple[str, dict[str, str]]]:
        queries: list[tuple[str, dict[str, str]]] = []
        title = (reference.get("title") or "").strip()
        first_author = (reference.get("first_author") or "").strip()
        year = re.sub(r"[^0-9]", "", reference.get("year") or "")[:4]
        journal = (reference.get("journal") or "").strip()

        if title and "exact_title" in self.capabilities:
            queries.append(("exact_title", {"bTitle": f'"{title}"'}))
            normalized = normalize_text(title)
            if "normalized_title" in self.capabilities and normalized and normalized != normalize_text(f'"{title}"'):
                queries.append(("normalized_title", {"bTitle": normalized}))
            words = normalized.split()
            if "partial_title" in self.capabilities and len(words) > 8:
                queries.append(("partial_title", {"bTitle": " ".join(words[:8])}))
        if first_author and year and "author_year" in self.capabilities:
            queries.append(("author_year", {"bAuthors": first_author, "bYear": year}))
        elif first_author and "author" in self.capabilities:
            queries.append(("author", {"bAuthors": first_author}))
        if journal and year and "journal_year" in self.capabilities:
            queries.append(("journal_year", {"bPublisher": journal, "bYear": year}))

        seen: set[str] = set()
        unique: list[tuple[str, dict[str, str]]] = []
        for name, params in queries:
            key = urlencode(params)
            if key not in seen:
                seen.add(key)
                unique.append((name, params))
        return unique

    async def _fetch_html(self, url: str) -> tuple[str, int]:
        cached = read_cache(self.db, self.source, url)
        if cached and "html" in cached:
            return cached["html"], 0

        async def request() -> str:
            if self.settings.wsc_use_playwright:
                from playwright.async_api import async_playwright

                async with async_playwright() as playwright:
                    browser = await playwright.chromium.launch(headless=True)
                    try:
                        page = await browser.new_page()
                        await page.goto(url, timeout=self.settings.request_timeout_seconds * 1000)
                        await page.wait_for_load_state("domcontentloaded")
                        return await page.content()
                    finally:
                        await browser.close()
            async with httpx.AsyncClient(
                timeout=self.settings.request_timeout_seconds,
                headers={"User-Agent": "ReferenceVerifier/0.1 (academic reference verification)"},
                follow_redirects=True,
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.text

        html, retries, error = await retry_async(request)
        if error or html is None:
            raise RuntimeError(f"WSC request failed: {error}")
        write_cache(self.db, self.source, url, {"html": html})
        await asyncio.sleep(self.settings.request_delay_seconds)
        return html, retries

    def _parse_records(self, html: str, request_url: str) -> list[SourceCandidate]:
        soup = BeautifulSoup(html, "html.parser")
        section = soup.select_one("section.references") or soup
        records: list[SourceCandidate] = []
        for paragraph in section.select("p"):
            link = paragraph.select_one('a[href*="refincluded/"]')
            if not link:
                continue
            raw = paragraph.get_text(" ", strip=True)
            if not raw:
                continue
            href = link.get("href") or ""
            id_match = re.search(r"refincluded/(\d+)", href)
            record_id = id_match.group(1) if id_match else None
            strong = paragraph.find("strong")
            italic = paragraph.find("i")
            bold = paragraph.find("b")
            doi_link = paragraph.select_one('a[href*="doi.org/"]')
            doi = doi_link.get_text(strip=True) if doi_link else None
            if not doi:
                doi_match = re.search(r"\b10\.\d{4,9}/\S+", raw)
                doi = doi_match.group(0).rstrip(".,;") if doi_match else None

            year = strong.get_text(strip=True).strip("()") if strong else None
            journal = italic.get_text(" ", strip=True) if italic else None
            volume = bold.get_text(strip=True) if bold else None
            authors_text = ""
            if strong:
                authors_text = paragraph.get_text(" ", strip=True).split(strong.get_text(strip=True))[0]
            title = ""
            if strong:
                remainder = paragraph.get_text(" ", strip=True).split(
                    strong.get_text(strip=True), 1
                )[-1]
                if italic and italic.get_text(strip=True) in remainder:
                    title = remainder.split(italic.get_text(strip=True), 1)[0]
                elif bold and bold.get_text(strip=True) in remainder:
                    title = remainder.split(bold.get_text(strip=True), 1)[0]
            title = re.sub(r"\s+", " ", title).strip(" .,;:")

            records.append(
                SourceCandidate(
                    title=title or None,
                    authors=parse_author_list(authors_text),
                    year=year,
                    journal=journal,
                    volume=volume,
                    doi=doi,
                    url=urljoin(self.settings.wsc_base_url, f"/refincluded/{record_id}")
                    if record_id
                    else request_url,
                    record_id=record_id,
                    raw_record=raw,
                )
            )
        return records

    async def _search_one(
        self, strategy: str, params: dict[str, str]
    ) -> SearchAttemptResult:
        base = f"{self.settings.wsc_base_url}/bibliography/search?{urlencode(params)}"
        url = base
        candidates: list[SourceCandidate] = []
        pages = 0
        retries_total = 0
        error: str | None = None
        try:
            while pages < max(1, self.settings.max_wsc_pages):
                html, retries = await self._fetch_html(url)
                retries_total += retries
                soup = BeautifulSoup(html, "html.parser")
                if soup.select_one("h5") and "no results" in soup.select_one("h5").get_text(strip=True).lower():
                    break
                found = self._parse_records(html, url)
                candidates.extend(found)
                pages += 1
                if len(candidates) >= self.settings.max_results_per_query:
                    break
                next_link = soup.select_one("a.pagination-next")
                if not next_link or not next_link.get("href"):
                    break
                url = urljoin(self.settings.wsc_base_url, next_link["href"])
        except Exception as exc:  # noqa: BLE001 - reported as SEARCH ERROR
            error = f"{type(exc).__name__}: {exc}"

        status = SourceStatus.SEARCH_ERROR if error else (
            SourceStatus.FOUND if candidates else SourceStatus.NOT_FOUND
        )
        return SearchAttemptResult(
            strategy=strategy,
            query=urlencode(params),
            status=status,
            url=base,
            result_count=len(candidates),
            error_message=error,
            retries=retries_total,
            raw_excerpt=(candidates[0].raw_record[:1000] if candidates else None),
            candidates=candidates[: self.settings.max_results_per_query],
        )

    async def search(
        self, reference: dict, stop_callback: StopCallback | None = None
    ) -> SourceSearchResult:
        result = SourceSearchResult(source=self.source)
        for strategy, params in self.build_queries(reference):
            attempt = await self._search_one(strategy, params)
            result.attempts.append(attempt)
            result.candidates.extend(attempt.candidates)
            if stop_callback and stop_callback(result.candidates):
                break
            if attempt.status == SourceStatus.FOUND and len(result.candidates) >= 5:
                break
        return result
