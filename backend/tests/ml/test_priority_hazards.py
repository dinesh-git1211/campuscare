"""Hazards the first rule set missed, and the harmless phrases that must stay non-Critical."""

import pytest

from app.services.priority import suggest_priority


@pytest.mark.parametrize("text", [
    "Exposed wires near the stairs",
    "Bare wires hanging from the ceiling",
    "Burning smell from the switchboard",
    "Strong gas smell in the chemistry lab",
    "Fire in the server room",
    "Sparking socket next to the fire exit",  # a harmless phrase must not hide a real hazard
    "Fire exit blocked and short circuits in the corridor",
    "Electric shocks from the water cooler",
])
def test_missed_hazards_are_critical(text):
    assert suggest_priority(text, "")["suggested_priority"] == "Critical"


@pytest.mark.parametrize("text", [
    "No smoke or sparks, just a flickering light",
    "No gas smell, only a leaking tap",
    "Fire exit sign unlit",
    "Fire extinguisher refill is due",
    "Smoke detector battery beeps every minute",
])
def test_guard_phrases_stay_non_critical(text):
    assert suggest_priority(text, "")["suggested_priority"] != "Critical"