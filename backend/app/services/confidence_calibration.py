"""Platt-style confidence calibration loaded from evaluation results."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from app.config import get_settings


@dataclass(frozen=True)
class Calibration:
    a: float = 1.0
    b: float = 0.0
    version: str = "uncalibrated"
    samples: int = 0
    trained_at: str | None = None
    status: str = "identity"

    def apply(self, value: float) -> float:
        probability = min(max(value, 1e-4), 1.0 - 1e-4)
        logit = math.log(probability / (1.0 - probability))
        return 1.0 / (1.0 + math.exp(-(self.a * logit + self.b)))


def load_calibration(path: Path | None = None) -> Calibration:
    settings = get_settings()
    target = path or settings.calibration_path
    if not target.exists():
        return Calibration()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
        if payload.get("status") != "trained":
            return Calibration()
        return Calibration(
            a=float(payload["a"]),
            b=float(payload["b"]),
            version=str(payload.get("version", "trained")),
            samples=int(payload.get("samples", 0)),
            trained_at=payload.get("trained_at"),
            status="trained",
        )
    except (OSError, ValueError, KeyError, TypeError):
        return Calibration()


def calibrate_confidence(value: float, path: Path | None = None) -> float:
    settings = get_settings()
    if not settings.apply_calibration:
        return value
    return round(load_calibration(path).apply(value), 4)


def save_calibration(calibration: Calibration, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(calibration), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
