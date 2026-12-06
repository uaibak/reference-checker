"""Record replay fixtures for every query generated from the gold set.

Run from backend/:
    .venv/bin/python -m evaluation.record_gold_fixtures --limit 1
    .venv/bin/python -m evaluation.record_gold_fixtures --ids ref-001,ref-011

This makes live requests to WSC and the configured Scholar provider.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from urllib.parse import urlencode

from app.config import get_settings
from app.services.google_scholar_client import GoogleScholarClient
from app.services.reference_parser import parse_reference
from app.services.wsc_client import WSCClient
from evaluation.record_fixtures import record_scholar, record_wsc
from evaluation.run_evaluation import PROJECT_ROOT, load_gold_set


class DummyDb:
    pass


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gold-set",
        type=Path,
        default=PROJECT_ROOT / "evaluation" / "gold_set.jsonl",
    )
    parser.add_argument("--ids", default=None, help="Comma-separated gold set IDs")
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--sources", default="wsc,scholar")
    parser.add_argument("--delay", type=float, default=None)
    args = parser.parse_args()

    settings = get_settings()
    delay = args.delay if args.delay is not None else settings.request_delay_seconds
    requested_ids = set(args.ids.split(",")) if args.ids else None
    sources = {source.strip() for source in args.sources.split(",")}
    rows = load_gold_set(args.gold_set)

    recorded = 0
    for gold in rows:
        if requested_ids and gold["id"] not in requested_ids:
            continue
        if not requested_ids and recorded >= args.limit:
            break
        reference = parse_reference(gold["original_citation"]).as_dict()

        if "wsc" in sources:
            client = WSCClient(DummyDb())
            for _, params in client.build_queries(reference):
                url = f"{settings.wsc_base_url}/bibliography/search?{urlencode(params)}"
                try:
                    print(record_wsc(url))
                except Exception as exc:  # noqa: BLE001 - continue recording other fixtures
                    print(f"WSC failed for {url}: {exc}")
                time.sleep(delay)

        if "scholar" in sources:
            client = GoogleScholarClient(DummyDb())
            for _, query in client.build_queries(reference):
                try:
                    print(record_scholar(query))
                except Exception as exc:  # noqa: BLE001
                    print(f"Scholar failed for {query}: {exc}")
                time.sleep(delay)

        recorded += 1


if __name__ == "__main__":
    main()
