from pathlib import Path

from app.services.reference_parser import parse_reference
from evaluation.metrics import binary_metrics, found_metrics, status_metrics
from evaluation.run_evaluation import compare_field, load_gold_set, parser_evaluation

GOLD_SET = Path(__file__).resolve().parents[2] / "evaluation" / "gold_set.jsonl"


def test_binary_metrics():
    metrics = binary_metrics(tp=8, fp=2, fn=0, tn=10)
    assert metrics["precision"] == 0.8
    assert metrics["recall"] == 1.0
    assert metrics["f1"] == round(2 * 0.8 * 1.0 / 1.8, 4)


def test_found_metrics_and_status_metrics():
    assert found_metrics("FOUND", "FOUND") == {"tp": 1, "fp": 0, "fn": 0, "tn": 0}
    assert found_metrics("NOT FOUND", "FOUND") == {"tp": 0, "fp": 1, "fn": 0, "tn": 0}
    result = status_metrics([("FOUND", "FOUND"), ("NOT FOUND", "FOUND")])
    assert result["labelled"] == 2
    assert result["accuracy"] == 0.5
    assert result["per_status"]["FOUND"]["precision"] == 0.5


def test_gold_set_first_row_parses_to_expected_fields():
    gold = load_gold_set(GOLD_SET)[0]
    parsed = parse_reference(gold["original_citation"]).as_dict()
    fields, errors = parser_evaluation(gold, parsed)
    assert errors == []
    assert all(fields.values())
    assert compare_field("doi", None, None)
