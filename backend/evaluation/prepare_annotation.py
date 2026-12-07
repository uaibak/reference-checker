"""Prepare an evidence worksheet for manual gold-set annotation.

This script never fills labels automatically. It retrieves candidates so a human
can decide, then optionally merges a completed worksheet back into the gold set.

Examples:
    .venv/bin/python -m evaluation.prepare_annotation
    .venv/bin/python -m evaluation.prepare_annotation --apply-labels annotation/labels.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("SOURCE_MODE", "live")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.adapters.factory import get_adapter
from app.adapters.registry import source_keys
from app.database import Base
from app.services.reference_parser import parse_reference
from evaluation.run_evaluation import load_gold_set

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_STATUSES = {
    "FOUND",
    "POSSIBLE MATCH",
    "MANUAL REVIEW",
    "NOT FOUND",
    "SEARCH ERROR",
    "NOT SEARCHED",
    "SKIPPED",
}


def candidate_dict(candidate: Any) -> dict[str, Any]:
    return {
        "title": candidate.title,
        "authors": candidate.authors,
        "year": candidate.year,
        "journal": candidate.journal,
        "doi": candidate.doi,
        "url": candidate.url,
        "record_id": candidate.record_id,
        "citation_count": candidate.citation_count,
        "raw_record": (candidate.raw_record or "")[:500] or None,
    }


async def collect_source(reference: dict[str, Any], source: str, db: Any) -> dict[str, Any]:
    try:
        result = await get_adapter(source, db).search(reference)
    except Exception as exc:  # noqa: BLE001 - annotation sheet keeps the error visible
        return {
            "status": "SEARCH ERROR",
            "error": f"{type(exc).__name__}: {exc}",
            "attempts": [],
            "candidates": [],
        }
    return {
        "status": result.status,
        "error": None,
        "attempts": [
            {
                "strategy": attempt.strategy,
                "query": attempt.query,
                "url": attempt.url,
                "status": attempt.status,
                "result_count": attempt.result_count,
                "error_message": attempt.error_message,
            }
            for attempt in result.attempts
        ],
        "candidates": [candidate_dict(candidate) for candidate in result.candidates],
    }


async def build_worksheet(
    gold_rows: list[dict[str, Any]], sources: list[str], db: Any
) -> list[dict[str, Any]]:
    worksheet: list[dict[str, Any]] = []
    for gold in gold_rows:
        parsed = parse_reference(gold["original_citation"]).as_dict()
        reference = dict(parsed)
        reference["original_citation"] = gold["original_citation"]

        source_data: dict[str, Any] = {}
        for source in sources:
            source_data[source] = await collect_source(reference, source, db)

        worksheet.append(
            {
                "id": gold["id"],
                "reference_number": gold.get("reference_number"),
                "original_citation": gold["original_citation"],
                "parsed": parsed,
                "current_labels": {
                    source: gold.get(f"expected_{source}_status") for source in sources
                },
                "current_accepted_urls": gold.get("accepted_candidate_urls") or [],
                "sources": source_data,
                "annotation": {
                    f"expected_{source}_status": gold.get(f"expected_{source}_status")
                    for source in sources
                },
                "accepted_candidate_urls_by_source": gold.get(
                    "accepted_candidate_urls_by_source", {}
                ),
                "expected_combined_status": gold.get("expected_combined_status"),
                "label_source": "pending_manual_annotation",
                "annotator": None,
                "annotated_at": None,
                "notes": "",
            }
        )
    return worksheet


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def apply_labels(gold_path: Path, labels_path: Path, output_path: Path) -> int:
    gold_rows = load_gold_set(gold_path)
    label_rows = {row["id"]: row for row in load_gold_set(labels_path)}
    updated = 0

    for gold in gold_rows:
        label = label_rows.get(gold["id"])
        if not label:
            continue
        for source in source_keys():
            key = f"expected_{source}_status"
            value = label.get(key)
            if value is None:
                continue
            if value not in ALLOWED_STATUSES:
                raise ValueError(f"{gold['id']}/{source}: invalid status {value!r}")
            gold[key] = value
        accepted = label.get("accepted_candidate_urls_by_source")
        if accepted:
            gold["accepted_candidate_urls_by_source"] = accepted
        if label.get("expected_combined_status"):
            gold["expected_combined_status"] = label["expected_combined_status"]
        if label.get("notes"):
            gold["notes"] = label["notes"]
        if label.get("annotator"):
            gold["annotator"] = label["annotator"]
            gold["label_source"] = "manual_annotation"
        if label.get("annotated_at"):
            gold["annotated_at"] = label["annotated_at"]
        updated += 1

    write_jsonl(output_path, gold_rows)
    return updated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gold-set",
        type=Path,
        default=PROJECT_ROOT / "evaluation" / "gold_set.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "evaluation" / "annotation" / "candidates.jsonl",
    )
    parser.add_argument(
        "--sources",
        nargs="*",
        default=None,
        help="Subset of registered sources to collect; defaults to all.",
    )
    parser.add_argument(
        "--apply-labels",
        type=Path,
        help="Merge a completed annotation worksheet into the gold set.",
    )
    parser.add_argument(
        "--output-gold-set",
        type=Path,
        default=None,
        help="Destination for --apply-labels; defaults to overwriting --gold-set.",
    )
    args = parser.parse_args()

    if args.apply_labels:
        destination = args.output_gold_set or args.gold_set
        count = apply_labels(args.gold_set, args.apply_labels, destination)
        print(f"Applied labels to {count} references: {destination}")
        return

    sources = args.sources or source_keys()
    unknown = [source for source in sources if source not in source_keys()]
    if unknown:
        raise SystemExit(f"Unknown source(s): {', '.join(unknown)}")

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    try:
        worksheet = asyncio.run(build_worksheet(load_gold_set(args.gold_set), sources, db))
    finally:
        db.close()

    write_jsonl(args.output, worksheet)
    print(f"Wrote annotation worksheet for {len(worksheet)} references: {args.output}")


if __name__ == "__main__":
    main()
