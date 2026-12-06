"""Render evaluation results as a human-readable Markdown report."""

from __future__ import annotations

from typing import Any


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def render_report(summary: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    parser = summary["parser"]
    sources = summary["sources"]
    combined = summary["combined"]
    meta = summary["metadata"]

    out = [
        "# Reference verification evaluation",
        "",
        f"Generated: `{meta['generated_at']}`  ",
        f"Gold set: `{meta['gold_set']}`  ",
        f"Source mode: `{meta['source_mode']}`  ",
        f"Scholar provider: `{meta['scholar_provider']}`  ",
        f"Parser version: `{meta['parser_version']}`  ",
        f"Matcher version: `{meta['matcher_version']}`",
        "",
        f"References evaluated: **{meta['total_references']}**",
        "",
        "## Parser accuracy",
        "",
        _table(
            ["Field", "Labelled", "Exact match"],
            [
                [field, values["count"], f"{values['accuracy'] * 100:.1f}%"]
                for field, values in parser.items()
            ],
        ),
        "",
        "## Source verification",
        "",
    ]

    for source, values in sources.items():
        out.extend([f"### {source.upper()}", ""])
        out.append(
            _table(
                ["Metric", "Value"],
                [
                    ["Labelled", values["status"].get("labelled", 0)],
                    ["Status accuracy", f"{values['status'].get('accuracy', 0) * 100:.1f}%"],
                    ["Found precision", f"{values['found']['precision'] * 100:.1f}%"],
                    ["Found recall", f"{values['found']['recall'] * 100:.1f}%"],
                    ["Found F1", f"{values['found']['f1'] * 100:.1f}%"],
                    ["Fixtures missing", values["fixtures_missing"]],
                ],
            )
        )
        out.append("")
        if values["status"].get("per_status"):
            out.append(
                _table(
                    ["Status", "Precision", "Recall", "F1", "Support"],
                    [
                        [
                            status,
                            f"{scores['precision'] * 100:.1f}%",
                            f"{scores['recall'] * 100:.1f}%",
                            f"{scores['f1'] * 100:.1f}%",
                            scores["support"],
                        ]
                        for status, scores in values["status"]["per_status"].items()
                    ],
                )
            )
            out.append("")

    out.extend(
        [
            "## Combined status",
            "",
            f"Labelled: **{combined.get('labelled', 0)}**  ",
            f"Accuracy: **{combined.get('accuracy', 0) * 100:.1f}%**",
            "",
            "## Candidate ranking",
            "",
        ]
    )
    ranking_rows = []
    for source, values in sources.items():
        ranking_rows.append(
            [
                source.upper(),
                values["rank"].get("count", 0),
                values["rank"].get("rank1", 0),
                values["rank"].get("rank3", 0),
            ]
        )
    out.append(
        _table(
            ["Source", "Labelled", "Accepted @1", "Accepted @3"],
            ranking_rows,
        )
    )

    errors = [row for row in rows if row.get("parse_errors")]
    out.extend(["", "## Parser errors", ""])
    if errors:
        out.append(
            _table(
                ["Reference", "Title match", "Errors"],
                [
                    [
                        row["id"],
                        "yes" if row["parser"].get("title") else "no",
                        "; ".join(row["parse_errors"]),
                    ]
                    for row in errors
                ],
            )
        )
    else:
        out.append("No parser errors on labelled fields.")

    out.extend(
        [
            "",
            "## Interpretation",
            "",
            "Status metrics are computed only where the gold set contains a manually verified "
            "expected status. References with missing replay fixtures are reported as such and "
            "are not counted as failures.",
            "",
            "## Limitations",
            "",
            "- The current gold set contains only 25 references from a single GB/T 7714 style; "
            "100% parser accuracy is not evidence of generalisation.",
            "- Labels were curated by a single annotator from the supplied citations, not by "
            "independent double annotation.",
            "- Source labels are currently available for one reference only. Precision, recall "
            "and combined-status accuracy will remain low-coverage until more records are "
            "manually labelled and their fixtures recorded.",
        ]
    )
    return "\n".join(out) + "\n"
