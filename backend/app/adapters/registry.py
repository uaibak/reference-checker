"""Central source registry used by orchestration and the API."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import SourceAdapter
from app.adapters.fake import FakeSourceAdapter
from app.adapters.replay import (
    ReplayCrossrefAdapter,
    ReplayDataCiteAdapter,
    ReplayOpenAlexAdapter,
    ReplayScholarAdapter,
    ReplaySemanticScholarAdapter,
    ReplayWSCAdapter,
)
from app.adapters.scholarly import (
    CrossrefAdapter,
    DataCiteAdapter,
    OpenAlexAdapter,
    SemanticScholarAdapter,
)
from app.config import get_settings
from app.services.google_scholar_client import GoogleScholarClient
from app.services.wsc_client import WSCClient


@dataclass(frozen=True)
class SourceSpec:
    key: str
    label: str
    description: str
    adapter_type: str
    capabilities: frozenset[str] = field(default_factory=frozenset)
    requires_key: bool = False
    default_selected: bool = False


CAPABILITIES = frozenset(
    {
        "doi", "exact_title", "normalized_title", "partial_title", "title",
        "title_author", "author_year", "author", "journal_year", "citation",
    }
)

SOURCE_SPECS: dict[str, SourceSpec] = {
    "wsc": SourceSpec(
        "wsc", "World Spider Catalog", "WSC bibliography records", "wsc_bibliography",
        frozenset({"exact_title", "normalized_title", "partial_title", "author_year", "author", "journal_year"}),
        default_selected=True,
    ),
    "scholar": SourceSpec(
        "scholar", "Google Scholar", "Scholar-indexed publication records", "serpapi_scholar",
        frozenset({"exact_title", "title_author", "author_year", "doi", "citation"}),
        requires_key=True, default_selected=True,
    ),
    "crossref": SourceSpec(
        "crossref", "Crossref", "DOI registration and journal metadata", "crossref",
        frozenset({"doi", "exact_title", "title_author", "author_year", "journal_year"}),
        default_selected=True,
    ),
    "openalex": SourceSpec(
        "openalex", "OpenAlex", "Open scholarly works and citation metadata", "openalex",
        frozenset({"doi", "exact_title", "title_author", "author_year", "journal_year"}),
        default_selected=True,
    ),
    "datacite": SourceSpec(
        "datacite", "DataCite", "DOI registration for research data and publications", "datacite",
        frozenset({"doi", "exact_title", "title_author", "title"}),
        default_selected=True,
    ),
    "semantic_scholar": SourceSpec(
        "semantic_scholar", "Semantic Scholar", "AI-indexed scholarly papers and citations", "semantic_scholar",
        frozenset({"doi", "exact_title", "title_author", "author_year"}),
        default_selected=False,
    ),
}


def list_sources() -> list[dict[str, Any]]:
    settings = get_settings()
    scholar_ready = settings.scholar_provider not in ("none", "") and (
        bool(settings.scholar_api_key) or settings.scholar_provider == "direct"
    )
    if settings.source_mode != "live":
        scholar_ready = True
    result = []
    for spec in SOURCE_SPECS.values():
        result.append(
            {
                "key": spec.key,
                "label": spec.label,
                "description": spec.description,
                "adapter_type": spec.adapter_type,
                "capabilities": sorted(spec.capabilities),
                "requires_key": spec.requires_key,
                "configured": True if spec.key != "scholar" else scholar_ready,
                "default_selected": spec.default_selected,
            }
        )
    return result


def source_keys() -> list[str]:
    return list(SOURCE_SPECS)


def get_adapter(source: str, db: Session) -> SourceAdapter:
    settings = get_settings()
    mode = (
        settings.wsc_adapter if source == "wsc"
        else settings.scholar_adapter if source == "scholar"
        else None
    ) or settings.source_mode
    mode = mode.lower()

    if mode == "fake":
        return FakeSourceAdapter(source)
    if mode == "replay":
        replay = {
            "wsc": ReplayWSCAdapter,
            "scholar": ReplayScholarAdapter,
            "crossref": ReplayCrossrefAdapter,
            "openalex": ReplayOpenAlexAdapter,
            "datacite": ReplayDataCiteAdapter,
            "semantic_scholar": ReplaySemanticScholarAdapter,
        }
        adapter_class = replay.get(source)
        if adapter_class is None:
            raise ValueError(f"No replay adapter for source '{source}'")
        return adapter_class(db)
    if mode == "live":
        live = {
            "wsc": WSCClient,
            "scholar": GoogleScholarClient,
            "crossref": CrossrefAdapter,
            "openalex": OpenAlexAdapter,
            "datacite": DataCiteAdapter,
            "semantic_scholar": SemanticScholarAdapter,
        }
        adapter_class = live.get(source)
        if adapter_class is None:
            raise ValueError(f"Unknown source '{source}'")
        return adapter_class(db)
    raise ValueError(f"Unknown adapter mode '{mode}'")
