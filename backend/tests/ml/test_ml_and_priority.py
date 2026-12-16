"""Offline pytest suite for the ML category classifier and deterministic priority engine."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from app.ml import classifier
from app.services.priority import suggest_priority


@pytest.fixture(autouse=True)
def _reset_ml_cache():
    classifier.reset_model_cache()
    yield
    classifier.reset_model_cache()


# --- ML Classifier Tests ---


def test_real_model_predicts_valid_categories():
    if not classifier.MODEL_PATH.exists():
        pytest.skip("Trained category_classifier.joblib not present in backend/ml_artifacts/")

    cases = [
        ("Ceiling fan not spinning", "Middle fan in Room 204 hums and does not rotate.", "Electrical"),
        ("Wi-Fi down in Library", "Campus wireless network disconnects every 5 minutes on Floor 2.", "IT / Networking"),
        ("Leaking washbasin tap", "The faucet in Block B washroom drips nonstop.", "Plumbing"),
        ("Overflowing dustbins", "Corridor trash bins outside Room 112 are spilling litter.", "Housekeeping"),
        ("Broken wooden bench leg", "Front desk leg snapped in Academic Block A Room 204.", "Infrastructure"),
        ("Classroom projector dead", "Ceiling projector flashes lamp error and will not display slides.", "Equipment"),
    ]
    for title, desc, expected in cases:
        res = classifier.predict_category(title, desc)
        assert res["predicted_category"] == expected
        assert isinstance(res["ai_confidence"], float)
        assert 0.0 <= res["ai_confidence"] <= 1.0
        assert res["needs_manual_review"] is (res["ai_confidence"] < 0.50)


def test_low_confidence_sets_needs_manual_review(monkeypatch):
    fake = MagicMock()
    fake.classes_ = np.array(["Electrical", "Equipment", "Infrastructure"])
    fake.predict_proba.return_value = np.array([[0.42, 0.35, 0.23]])

    monkeypatch.setattr(classifier, "_model", fake)
    monkeypatch.setattr(classifier, "_load_attempted", True)

    res = classifier.predict_category("Weird noise", "Something strange near corridor")
    assert res == {
        "predicted_category": "Electrical",
        "ai_confidence": 0.42,
        "needs_manual_review": True,
    }


def test_high_confidence_clears_manual_review(monkeypatch):
    fake = MagicMock()
    fake.classes_ = np.array(["Plumbing", "Housekeeping"])
    fake.predict_proba.return_value = np.array([[0.87, 0.13]])

    monkeypatch.setattr(classifier, "_model", fake)
    monkeypatch.setattr(classifier, "_load_attempted", True)

    res = classifier.predict_category("Tap leaking", "Washroom tap dripping nonstop")
    assert res == {
        "predicted_category": "Plumbing",
        "ai_confidence": 0.87,
        "needs_manual_review": False,
    }


def test_missing_model_falls_back_to_unclassified(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(classifier, "MODEL_PATH", tmp_path / "does_not_exist.joblib")

    res = classifier.predict_category("Broken fan", "Ceiling fan stopped in Room 204")
    assert res == {
        "predicted_category": "Unclassified",
        "ai_confidence": None,
        "needs_manual_review": True,
    }


def test_blank_input_falls_back_to_unclassified():
    res = classifier.predict_category("   ", "")
    assert res == {
        "predicted_category": "Unclassified",
        "ai_confidence": None,
        "needs_manual_review": True,
    }


def test_inference_exception_falls_back_safely(monkeypatch):
    broken = MagicMock()
    broken.predict_proba.side_effect = RuntimeError("corrupted pipeline")

    monkeypatch.setattr(classifier, "_model", broken)
    monkeypatch.setattr(classifier, "_load_attempted", True)

    res = classifier.predict_category("Broken fan", "Fan stopped working")
    assert res == {
        "predicted_category": "Unclassified",
        "ai_confidence": None,
        "needs_manual_review": True,
    }


def test_singleton_loads_model_once(monkeypatch, tmp_path: Path):
    fake_file = tmp_path / "model.joblib"
    fake_file.write_bytes(b"placeholder")
    fake_model = MagicMock()
    fake_model.classes_ = np.array(["Electrical"])
    fake_model.predict_proba.return_value = np.array([[0.91]])

    load_mock = MagicMock(return_value=fake_model)
    monkeypatch.setattr(classifier, "MODEL_PATH", fake_file)
    monkeypatch.setattr(classifier.joblib, "load", load_mock)

    classifier.predict_category("Fan broken", "Room 101")
    classifier.predict_category("Light dead", "Room 102")
    assert load_mock.call_count == 1


# --- Deterministic Priority Rule Engine Tests ---


@pytest.mark.parametrize(
    "title,desc",
    [
        ("Sparking wall socket", "Blue sparks flew out when plugging in a laptop charger."),
        ("Exposed live wire", "Bare copper wiring sticking out of hostel corridor junction box."),
        ("Gas leak in chemistry lab", "Bunsen burner line smells of gas near bench 4."),
        ("Ceiling plaster collapsing", "Large chunks of concrete plaster fell in Hostel corridor."),
        ("Severe flooding in bathroom", "Main riser sheared off, flooding the entire hallway."),
    ],
)
def test_priority_critical_hazards(title: str, desc: str):
    res = suggest_priority(title, desc)
    assert res["suggested_priority"] == "Critical"
    assert res["matched_rule"].startswith("critical_")


@pytest.mark.parametrize(
    "title,desc",
    [
        ("Fire exit sign unlit", "The green fire exit light above the stairwell is off."),
        ("Flickering tube light", "No smoke or sparks, just a flickering light in Room 204."),
        ("Smoke detector battery low", "Smoke detector battery beeps every minute in corridor."),
    ],
)
def test_priority_critical_context_guards_prevent_false_positives(title: str, desc: str):
    res = suggest_priority(title, desc)
    assert res["suggested_priority"] != "Critical"


@pytest.mark.parametrize(
    "title,desc",
    [
        ("Server down", "Local exam server is down during practical test."),
        ("No internet in lab", "All PCs have no internet access in Computer Lab 2 right now."),
        ("Main pipe burst", "Main water pipe burst outside Hostel Wing A."),
        ("Major water outage", "Zero water supply across Academic Block B washrooms."),
        ("Dead projector before lecture", "Classroom projector dead right before morning lecture."),
    ],
)
def test_priority_high_disruptions(title: str, desc: str):
    res = suggest_priority(title, desc)
    assert res["suggested_priority"] == "High"
    assert res["matched_rule"].startswith("high_")


@pytest.mark.parametrize(
    "title,desc",
    [
        ("Broken fan", "Ceiling fan not spinning in Room 204."),
        ("Leaking tap", "Washbasin tap in Block B drips continuously."),
        ("Broken chair", "Wooden backrest cracked in Library reading room."),
        ("Clogged drain", "Washroom sink drain is clogged and slow."),
    ],
)
def test_priority_medium_standard_faults(title: str, desc: str):
    res = suggest_priority(title, desc)
    assert res["suggested_priority"] == "Medium"
    assert res["matched_rule"].startswith("medium_")


@pytest.mark.parametrize(
    "title,desc",
    [
        ("Squeaky hinge", "Seminar room 1 door hinge squeaks when opened."),
        ("Faded paint", "Faded wall paint in Academic Block A Room 103."),
        ("Dusty board", "Dusty board and chalk tray in Room 205."),
        ("Minor wall scuff", "Minor wall scuff marks behind Admin waiting chairs."),
    ],
)
def test_priority_low_cosmetic_requests(title: str, desc: str):
    res = suggest_priority(title, desc)
    assert res["suggested_priority"] == "Low"
    assert res["matched_rule"].startswith("low_")
