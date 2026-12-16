"""Singleton Scikit-learn category classifier with safe Unclassified fallback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib

logger = logging.getLogger(__name__)

VALID_CATEGORIES = frozenset(
    {
        "Electrical",
        "IT / Networking",
        "Plumbing",
        "Housekeeping",
        "Infrastructure",
        "Equipment",
    }
)

REVIEW_THRESHOLD = 0.50
MODEL_PATH = Path(__file__).resolve().parents[2] / "ml_artifacts" / "category_classifier.joblib"

_model: Any | None = None
_load_attempted = False


def _fallback() -> dict[str, Any]:
    return {
        "predicted_category": "Unclassified",
        "ai_confidence": None,
        "needs_manual_review": True,
    }


def load_model(model_path: Path | None = None) -> Any | None:
    """Load the serialized pipeline once (safe to call from FastAPI lifespan)."""
    global _model, _load_attempted
    if _model is not None:
        return _model

    path = model_path or MODEL_PATH
    _load_attempted = True
    if not path.exists():
        logger.warning("ML model artifact not found at %s; using Unclassified fallback.", path)
        return None

    try:
        _model = joblib.load(path)
    except Exception:
        logger.exception("Failed to load ML model from %s; using Unclassified fallback.", path)
        _model = None
    return _model


def reset_model_cache() -> None:
    """Clear the cached model instance (used in tests)."""
    global _model, _load_attempted
    _model = None
    _load_attempted = False


def predict_category(title: str, description: str) -> dict[str, Any]:
    """Predict one of the 6 campus categories or gracefully fall back to Unclassified."""
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    if not clean_title and not clean_desc:
        return _fallback()

    # Format identically to training CSV ("Title — Description").
    combined = f"{clean_title} — {clean_desc}" if (clean_title and clean_desc) else (clean_title or clean_desc)

    model = _model if _load_attempted else load_model()
    if model is None:
        return _fallback()

    try:
        if hasattr(model, "predict_proba"):
            probs = model.predict_proba([combined])[0]
            best_idx = int(probs.argmax())
            label = str(model.classes_[best_idx])
            confidence: float | None = round(float(probs[best_idx]), 4)
        else:
            label = str(model.predict([combined])[0])
            confidence = None
    except Exception:
        logger.exception("ML inference failed; returning Unclassified fallback.")
        return _fallback()

    if label not in VALID_CATEGORIES:
        return _fallback()

    return {
        "predicted_category": label,
        "ai_confidence": confidence,
        "needs_manual_review": confidence is None or confidence < REVIEW_THRESHOLD,
    }
