"""Run deterministic evaluation against a labelled gold set.

Run from backend/:
    .venv/bin/python -m evaluation.run_evaluation
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("SOURCE_MODE", "replay")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("APPLY_CALIBRATION", "false")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.adapters.factory import get_adapter
from app.adapters.registry import source_keys
from app.adapters.replay import FixtureMissingError
from app.config import get_settings
from app.database import Base
from app.services.confidence_calibration import Calibration, save_calibration
from app.services.matching_engine import combined_status_many, select_best, source_status
from app.services.reference_parser import normalize_doi, normalize_text, parse_reference
from evaluation.calibration import fit_platt
from evaluation.metrics import accuracy, binary_metrics, found_metrics, status_metrics
from evaluation.report import render_report

PARSER_VERSION = "2026-12-06-gbt"
MATCHER_VERSION = "2026-12-07-calibration-ready-v1"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_gold_set(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def compare_field(field: str, expected: Any, actual: Any) -> bool:
    if field == "doi":
        return normalize_doi(expected) == normalize_doi(actual)
    if field == "year":
        return str(expected or "") == str(actual or "")
    return normalize_text(expected) == normalize_text(actual)


def parser_evaluation(gold: dict[str, Any], parsed: dict[str, Any]) -> tuple[dict[str, bool], list[str]]:
    fields = (
        "title",
        "first_author",
        "year",
        "journal",
        "volume",
        "issue",
        "pages",
        "doi",
        "publication_type",
    )
    results: dict[str, bool] = {}
    errors: list[str] = []
    for field in fields:
        expected = gold.get(f"expected_{field}")
        actual = parsed.get(field)
        matches = compare_field(field, expected, actual)
        results[field] = matches
        if not matches:
            errors.append(f"{field}: expected {expected!r}, got {actual!r}")
    return results, errors


async def evaluate_source(
    source: str,
    reference: dict[str, Any],
    expected_status: str | None,
    accepted_urls: list[str],
    db,
) -> dict[str, Any]:
    if not expected_status:
        return {"status": None, "rank": None, "candidate_count": 0}
    try:
        result = await get_adapter(source, db).search(reference)
    except FixtureMissingError as exc:
        return {
            "status": "FIXTURE MISSING",
            "rank": None,
            "candidate_count": 0,
            "error": str(exc),
        }
    evaluations = select_best(reference, [candidate.as_dict() for candidate in result.candidates])
    status = source_status(evaluations, result.status)
    urls = [candidate.url for candidate in result.candidates]
    rank = next(
        (index + 1 for index, url in enumerate(urls) if url in accepted_urls),
        None,
    )
    return {
        "status": status,
        "rank": rank,
        "candidate_count": len(result.candidates),
        "confidence": evaluations[0].confidence if evaluations else 0.0,
        "raw_confidence": evaluations[0].raw_confidence if evaluations else 0.0,
        "top_candidate": result.candidates[0].as_dict() if result.candidates else None,
    }


def summarize(rows: list[dict[str, Any]], settings) -> dict[str, Any]:
    parser_fields = (
        "title",
        "first_author",
        "year",
        "journal",
        "volume",
        "issue",
        "pages",
        "doi",
        "publication_type",
    )
    parser_summary = {
        field: accuracy(row["parser"][field] for row in rows)
        for field in parser_fields
    }

    sources: dict[str, Any] = {}
    for source in source_keys():
        labels = [
            (row[f"expected_{source}_status"], row["sources"][source]["status"])
            for row in rows
            if row[f"expected_{source}_status"]
            and row["sources"][source]["status"] not in (None, "FIXTURE MISSING")
        ]
        counts = [found_metrics(expected, actual) for expected, actual in labels]
        totals = {
            key: sum(count[key] for count in counts)
            for key in ("tp", "fp", "fn", "tn")
        }
        ranks = [
            row["sources"][source]["rank"]
            for row in rows
            if row[f"expected_{source}_status"] and row["sources"][source]["rank"] is not None
        ]
        sources[source] = {
            "status": status_metrics(labels),
            "found": binary_metrics(**totals),
            "fixtures_missing": sum(
                1 for row in rows
                if row[f"expected_{source}_status"]
                and row["sources"][source]["status"] == "FIXTURE MISSING"
            ),
            "rank": {
                "count": len(ranks),
                "rank1": sum(1 for rank in ranks if rank == 1),
                "rank3": sum(1 for rank in ranks if rank <= 3),
            },
        }

    combined_labels = [
        (row["expected_combined_status"], row["actual_combined_status"])
        for row in rows
        if row["expected_combined_status"] and row["actual_combined_status"] not in (None, "PENDING")
    ]
    calibration_scores: list[float] = []
    calibration_targets: list[int] = []
    for row in rows:
        for source in sources:
            expected = row.get(f"expected_{source}_status")
            data = row["sources"][source]
            if not expected or data["status"] in (None, "FIXTURE MISSING"):
                continue
            calibration_scores.append(data.get("raw_confidence", data.get("confidence", 0.0)))
            calibration_targets.append(1 if expected == "FOUND" else 0)
    calibration = fit_platt(calibration_scores, calibration_targets)

    label_coverage = {
        "total_references": len(rows),
        "sources": {
            source: sum(1 for row in rows if row.get(f"expected_{source}_status"))
            for source in sources
        },
        "combined": sum(1 for row in rows if row.get("expected_combined_status")),
    }
    return {
        "label_coverage": label_coverage,
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "gold_set": str(settings.fixtures_dir.parent / "gold_set.jsonl"),
            "source_mode": settings.source_mode,
            "scholar_provider": settings.scholar_provider,
            "parser_version": PARSER_VERSION,
            "matcher_version": MATCHER_VERSION,
            "total_references": len(rows),
        },
        "parser": parser_summary,
        "sources": sources,
        "combined": status_metrics(combined_labels),
        "calibration": {
            "status": calibration.status,
            "a": calibration.a,
            "b": calibration.b,
            "version": calibration.version,
            "samples": calibration.samples,
            "trained_at": calibration.trained_at,
        },
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "id",
        "reference_number",
        "title",
        "year",
        "first_author",
        *[f"{source}_status" for source in source_keys()],
        "expected_combined_status",
        "actual_combined_status",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fields, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gold-set",
        type=Path,
        default=PROJECT_ROOT / "evaluation" / "gold_set.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "evaluation" / "results",
    )
    args = parser.parse_args()

    settings = get_settings()
    rows = load_gold_set(args.gold_set)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    results: list[dict[str, Any]] = []
    try:
        for gold in rows:
            parsed = parse_reference(gold["original_citation"]).as_dict()
            fields, errors = parser_evaluation(gold, parsed)
            reference = dict(parsed)
            reference["original_citation"] = gold["original_citation"]

            source_data = {}
            for source in source_keys():
                accepted = gold.get("accepted_candidate_urls_by_source", {}).get(
                    source, gold.get("accepted_candidate_urls") or []
                )
                source_data[source] = asyncio.run(
                    evaluate_source(
                        source,
                        reference,
                        gold.get(f"expected_{source}_status"),
                        accepted,
                        db,
                    )
                )

            statuses = {
                source: data["status"]
                for source, data in source_data.items()
                if data["status"] and "FIXTURE MISSING" not in data["status"]
            }
            actual_combined = combined_status_many(statuses) if statuses else None

            results.append(
                {
                    "id": gold["id"],
                    "reference_number": gold["reference_number"],
                    "original_citation": gold["original_citation"],
                    "title": parsed.get("title"),
                    "year": parsed.get("year"),
                    "first_author": parsed.get("first_author"),
                    "parser": fields,
                    "parse_errors": errors,
                    **{
                        f"expected_{source}_status": gold.get(f"expected_{source}_status")
                        for source in source_data
                    },
                    "expected_combined_status": gold.get("expected_combined_status"),
                    "sources": source_data,
                    **{
                        f"{source}_status": data["status"]
                        for source, data in source_data.items()
                    },
                    "actual_combined_status": actual_combined,
                }
            )
    finally:
        db.close()

    summary = summarize(results, settings)
    save_calibration(Calibration(**summary["calibration"]), settings.calibration_path)
    (args.output_dir / "results.json").write_text(
        json.dumps({"summary": summary, "references": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_csv(args.output_dir / "results.csv", results)
    (args.output_dir / "report.md").write_text(render_report(summary, results), encoding="utf-8")
    print(f"Wrote {args.output_dir / 'report.md'}")


if __name__ == "__main__":
    main()
