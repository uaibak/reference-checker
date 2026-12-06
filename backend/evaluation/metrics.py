"""Small, dependency-free evaluation metrics."""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable


def binary_metrics(tp: int, fp: int, fn: int, tn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    accuracy = (tp + tn) / (tp + fp + fn + tn) if tp + fp + fn + tn else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
    }


def found_metrics(expected: str, actual: str) -> dict[str, int]:
    """Treat FOUND as positive; anything else as negative."""
    expected_positive = expected == "FOUND"
    actual_positive = actual == "FOUND"
    return {
        "tp": int(expected_positive and actual_positive),
        "fp": int(not expected_positive and actual_positive),
        "fn": int(expected_positive and not actual_positive),
        "tn": int(not expected_positive and not actual_positive),
    }


def status_metrics(labels: Iterable[tuple[str, str]]) -> dict[str, Any]:
    pairs = [(str(expected), str(actual)) for expected, actual in labels if expected]
    if not pairs:
        return {"labelled": 0, "accuracy": 0.0, "per_status": {}}

    counts = Counter(pairs)
    correct = sum(count for (expected, actual), count in counts.items() if expected == actual)
    all_statuses = sorted({status for pair in counts for status in pair})
    per_status: dict[str, dict[str, float]] = {}
    for status in all_statuses:
        tp = counts[(status, status)]
        fp = sum(
            count for (expected, actual), count in counts.items()
            if expected != status and actual == status
        )
        fn = sum(
            count for (expected, actual), count in counts.items()
            if expected == status and actual != status
        )
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_status[status] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": tp + fn,
        }
    return {
        "labelled": len(pairs),
        "accuracy": round(correct / len(pairs), 4),
        "per_status": per_status,
        "confusion": {f"{e} -> {a}": c for (e, a), c in sorted(counts.items())},
    }


def accuracy(values: Iterable[bool]) -> dict[str, Any]:
    items = list(values)
    if not items:
        return {"count": 0, "accuracy": 0.0}
    return {
        "count": len(items),
        "accuracy": round(sum(items) / len(items), 4),
    }
