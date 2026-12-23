"""Deterministic, non-ML keyword and hazard priority rule engine."""

from __future__ import annotations

import re

_HAZARD = r"(?:fire|smoke|sparks?|sparking|gas\s+leak|flooding)"

# Phrases where a hazard word is not an emergency. Only these words are removed before the
# Critical check, so a real hazard elsewhere in the same complaint is still caught.
_CRITICAL_FALSE_POSITIVE_RE = re.compile(
    rf"\b("
    rf"no\s+{_HAZARD}(?:\s+(?:or|and|no)\s+{_HAZARD})*"
    r"|not\s+(?:on\s+fire|smoking|sparking|flooding|collapsing)"
    r"|fire\s+(?:exit|alarm\s+test|drill|extinguisher\s+(?:check|refill|inspection)|safety\s+poster)"
    r"|smoke\s+detector\s+(?:battery|beep|beeping)"
    r"|prevent\s+flooding"
    r")\b",
    re.IGNORECASE,
)

_CRITICAL_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("critical_fire_or_smoke", re.compile(r"\b(on\s+fire|caught\s+fire|fire\s+broke|fire\s+in|flames?|burning\s+smell|smell\s+of\s+(?:burning|melting)|smoke\s+(rising|coming|filling|curling)|grey\s+smoke|black\s+smoke)\b", re.IGNORECASE)),
    ("critical_electrical_hazard", re.compile(r"\b(spark(?:s|ing|ed)?|exposed\s+(?:live\s+)?wir(?:es?|ing)|bare\s+(?:copper\s+)?wir(?:es?|ing)|short[\s-]circuit|electric(?:al)?\s+shocks?)\b", re.IGNORECASE)),
    ("critical_gas_leak", re.compile(r"\b(gas\s+(?:leak(?:ing)?|smell)|smells?\s+(?:faintly\s+)?of\s+gas|lpg\s+leak)\b", re.IGNORECASE)),
    ("critical_severe_flooding", re.compile(r"\b(severe\s+flood(?:ing)?|flooding\s+(?:the\s+)?(?:entire|whole|hallway|corridor|bathroom|basement|floor))\b", re.IGNORECASE)),
    ("critical_ceiling_collapse", re.compile(r"\b(ceiling\s+(?:plaster\s+)?collaps(?:e|ing|ed)|chunks?\s+of\s+(?:damp\s+)?(?:concrete\s+)?plaster\s+(?:broke|fell))\b", re.IGNORECASE)),
]

_HIGH_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("high_server_or_network_outage", re.compile(r"\b(server\s+(?:is\s+)?down|exam\s+hall\s+lan\s+outage|main\s+lab\s+router\s+down|no\s+(?:internet|wi-?fi|network).{0,40}\b(lab|exam|practical))\b", re.IGNORECASE)),
    ("high_major_plumbing_outage", re.compile(r"\b(main\s+(?:water\s+)?pipe\s+burst|pipe\s+burst|major\s+water\s+outage|zero\s+water\s+supply|no\s+water\s+supply)\b", re.IGNORECASE)),
    ("high_teaching_av_outage", re.compile(r"\b((?:dead|broken|not\s+working|won'?t\s+power\s+on)\s+(?:classroom\s+)?(?:projector|smart\s?board)|(?:projector|smart\s?board)\s+(?:is\s+)?dead).{0,45}\b(lecture|lab|class|exam|demo|seminar|presentation)\b", re.IGNORECASE)),
]

_MEDIUM_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("medium_electrical_fault", re.compile(r"\b(broken\s+fan|fan\s+not\s+(?:spinning|working)|flickering\s+(?:led|tube|light)|dead\s+(?:socket|outlet|light|bulb)|mcb\s+trips?)\b", re.IGNORECASE)),
    ("medium_plumbing_fault", re.compile(r"\b(leaking\s+(?:tap|faucet|pipe|valve)|tap\s+leaking|clogged\s+(?:drain|sink|toilet)|flush\s+(?:not\s+working|broken)|blocked\s+(?:drain|toilet|sink))\b", re.IGNORECASE)),
    ("medium_furniture_or_fixture", re.compile(r"\b(broken\s+(?:chair|desk|bench|lock|latch|window)|shattered\s+window|loose\s+(?:floor\s+)?tiles?|door\s+lock\s+broken)\b", re.IGNORECASE)),
    ("medium_it_or_equipment_fault", re.compile(r"\b(wi-?fi\s+(?:down|slow|disconnect)|no\s+internet|printer\s+jammed|monitor\s+(?:blank|dead)|keyboard\s+keys?\s+missing)\b", re.IGNORECASE)),
    ("medium_housekeeping_issue", re.compile(r"\b(overflowing\s+(?:dustbin|bin|trash)|uncleaned\s+washroom|dirty\s+washroom|foul\s+odor|cockroach|rat\s+droppings|spilled\s+food)\b", re.IGNORECASE)),
]

_LOW_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("low_cosmetic_or_routine", re.compile(r"\b(squeaky\s+(?:hinge|door|chair|window)|faded\s+(?:paint|signage|lines?)|dusty\s+(?:board|desks?|shelves?|blinds?)|minor\s+(?:wall\s+)?scuff|peeling\s+(?:and\s+faded\s+)?(?:wall\s+)?paint|cobwebs?|touch-?up\s+paint)\b", re.IGNORECASE)),
]


def suggest_priority(title: str, description: str) -> dict[str, str]:
    """Deterministically score complaint urgency as Critical, High, Medium, or Low."""
    text = f"{(title or '').strip()} — {(description or '').strip()}"

    critical_text = _CRITICAL_FALSE_POSITIVE_RE.sub(" ", text)
    for rule_name, pattern in _CRITICAL_RULES:
        if pattern.search(critical_text):
            return {"suggested_priority": "Critical", "matched_rule": rule_name}

    for rules, level in ((_HIGH_RULES, "High"), (_MEDIUM_RULES, "Medium"), (_LOW_RULES, "Low")):
        for rule_name, pattern in rules:
            if pattern.search(text):
                return {"suggested_priority": level, "matched_rule": rule_name}

    return {"suggested_priority": "Medium", "matched_rule": "default_medium"}
