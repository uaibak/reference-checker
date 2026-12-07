import json
from pathlib import Path

from app.services.confidence_calibration import calibrate_confidence
from app.services.reference_parser import parse_reference
from evaluation.calibration import fit_platt
from evaluation.metrics import binary_metrics, found_metrics, status_metrics
from evaluation.prepare_annotation import apply_labels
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


def test_apply_labels_only_updates_explicit_values(tmp_path):
    gold_path = tmp_path / "gold.jsonl"
    gold_path.write_text(
        "\n".join(
            [
                json.dumps({"id": "a", "original_citation": "A", "expected_wsc_status": None}),
                json.dumps({"id": "b", "original_citation": "B", "expected_wsc_status": None}),
            ]
        ),
        encoding="utf-8",
    )
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps(
            {
                "id": "a",
                "expected_wsc_status": None,
                "expected_crossref_status": "FOUND",
                "annotator": "reviewer-1",
                "annotated_at": "2026-12-07T00:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "updated.jsonl"

    updated = apply_labels(gold_path, labels_path, output)
    rows = load_gold_set(output)

    assert updated == 1
    assert rows[0]["expected_crossref_status"] == "FOUND"
    assert rows[0]["expected_wsc_status"] is None
    assert rows[0]["label_source"] == "manual_annotation"
    assert rows[1].get("expected_crossref_status") is None


def test_fit_platt_requires_enough_labels():
    result = fit_platt([0.8, 0.2], [1, 0])
    assert result.status == "insufficient_labels"
    assert result.samples == 2


def test_fit_platt_trains_and_preserves_order():
    scores = [0.1, 0.2, 0.3, 0.4, 0.15, 0.6, 0.7, 0.8, 0.9, 0.85]
    labels = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1]
    result = fit_platt(scores, labels)
    assert result.status == "trained"
    assert result.a > 0
    assert result.apply(0.9) > result.apply(0.1)


def test_calibrate_confidence_identity_without_artifact(tmp_path):
    assert calibrate_confidence(0.6, tmp_path / "missing.json") == 0.6
