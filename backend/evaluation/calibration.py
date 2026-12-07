"""Fit Platt scaling from labelled evaluation results."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from app.services.confidence_calibration import Calibration


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def fit_platt(scores: list[float], labels: list[int]) -> Calibration:
    """Fit p(label=1) = sigmoid(a * logit(score) + b) with Light Newton steps."""
    samples = len(scores)
    if samples < 10 or len(set(labels)) < 2:
        return Calibration(
            version="platt-v1",
            samples=samples,
            trained_at=datetime.now(timezone.utc).isoformat(),
            status="insufficient_labels",
        )

    a, b = 1.0, 0.0
    regularization = 1e-3
    for _ in range(100):
        g_a = g_b = 0.0
        h_aa = h_ab = h_bb = 0.0
        for score, label in zip(scores, labels):
            probability = min(max(score, 1e-6), 1.0 - 1e-6)
            logit = math.log(probability / (1.0 - probability))
            prediction = _sigmoid(a * logit + b)
            error = prediction - label
            weight = prediction * (1.0 - prediction)
            g_a += error * logit
            g_b += error
            h_aa += weight * logit * logit
            h_ab += weight * logit
            h_bb += weight

        g_a += regularization * (a - 1.0)
        g_b += regularization * b
        h_aa += regularization
        h_bb += regularization

        determinant = h_aa * h_bb - h_ab * h_ab
        if abs(determinant) < 1e-12:
            break
        step_a = (h_bb * g_a - h_ab * g_b) / determinant
        step_b = (-h_ab * g_a + h_aa * g_b) / determinant
        a -= step_a
        b -= step_b
        if abs(step_a) + abs(step_b) < 1e-8:
            break

    return Calibration(
        a=round(max(min(a, 25.0), -25.0), 6),
        b=round(max(min(b, 25.0), -25.0), 6),
        version="platt-v1",
        samples=samples,
        trained_at=datetime.now(timezone.utc).isoformat(),
        status="trained",
    )
