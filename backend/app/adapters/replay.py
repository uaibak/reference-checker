"""Deterministic adapters that replay previously recorded source responses."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.config import get_settings
from app.adapters.scholarly import (
    CrossrefAdapter,
    DataCiteAdapter,
    OpenAlexAdapter,
    SemanticScholarAdapter,
)
from app.services.google_scholar_client import GoogleScholarClient
from app.services.wsc_client import WSCClient


class FixtureMissingError(FileNotFoundError):
    pass


def fixture_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def fixture_path(source: str, key: str, suffix: str) -> Path:
    settings = get_settings()
    return settings.fixtures_dir / source / f"{key}.{suffix}"


class ReplayWSCAdapter(WSCClient):
    async def _fetch_html(self, url: str) -> tuple[str, int]:
        path = fixture_path("wsc", fixture_key(url), "html")
        if not path.exists():
            raise FixtureMissingError(f"Missing WSC fixture {path.name} for {url}")
        return path.read_text(encoding="utf-8"), 0


class _ReplayJSONMixin:
    source = "scholarly"

    async def _fetch(self, url: str, params: dict, headers: dict) -> dict:
        path = fixture_path(self.source, fixture_key(url), "json")
        if not path.exists():
            raise FixtureMissingError(f"Missing {self.source} fixture {path.name} for {url}")
        return json.loads(path.read_text(encoding="utf-8"))


class ReplayCrossrefAdapter(_ReplayJSONMixin, CrossrefAdapter):
    source = "crossref"


class ReplayOpenAlexAdapter(_ReplayJSONMixin, OpenAlexAdapter):
    source = "openalex"


class ReplayDataCiteAdapter(_ReplayJSONMixin, DataCiteAdapter):
    source = "datacite"


class ReplaySemanticScholarAdapter(_ReplayJSONMixin, SemanticScholarAdapter):
    source = "semantic_scholar"


class ReplayScholarAdapter(GoogleScholarClient):
    def configuration_error(self) -> str:
        return ""

    async def _request_provider(self, query: str) -> tuple[list[dict], str | None, int]:
        provider = self.settings.scholar_provider.lower()
        path = fixture_path("scholar", fixture_key(f"{provider}|{query}"), "json")
        if not path.exists():
            raise FixtureMissingError(f"Missing Scholar fixture {path.name} for {query}")
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.get("organic_results", data.get("scholar", []))
        return items[: self.settings.max_results_per_query], str(path), 0
