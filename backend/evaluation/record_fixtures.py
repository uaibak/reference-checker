"""Record live source responses as deterministic replay fixtures.

Usage from backend/:
    .venv/bin/python -m evaluation.record_fixtures wsc "https://wsc.nmbe.ch/bibliography/search?..."
    .venv/bin/python -m evaluation.record_fixtures scholar '"A total evidence phylogenetic analysis"'
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

import httpx

from app.adapters.replay import fixture_key, fixture_path
from app.config import get_settings
from app.database import SessionLocal
from app.services.google_scholar_client import GoogleScholarClient


def record_wsc(url: str) -> str:
    response = httpx.get(
        url,
        timeout=get_settings().request_timeout_seconds,
        headers={"User-Agent": "ReferenceVerifier/0.1 (fixture recording)"},
        follow_redirects=True,
    )
    response.raise_for_status()
    path = fixture_path("wsc", fixture_key(url), "html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    return str(path)


def record_scholar(query: str) -> str:
    settings = get_settings()
    db = SessionLocal()
    try:
        client = GoogleScholarClient(db)
        items, _, _ = asyncio.run(client._request_provider(query))
    finally:
        db.close()
    key = "organic_results" if settings.scholar_provider.lower() == "serpapi" else "scholar"
    path = fixture_path("scholar", fixture_key(f"{settings.scholar_provider}|{query}"), "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({key: items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=["wsc", "scholar"])
    parser.add_argument("queries", nargs="+")
    args = parser.parse_args()

    recorder = record_wsc if args.source == "wsc" else record_scholar
    for query in args.queries:
        print(f"{query} -> {recorder(query)}")


if __name__ == "__main__":
    sys.exit(main())
