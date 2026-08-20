"""
LeadPilot Nexus - Workflow condition evaluation.

Conditions are small declarative dicts, e.g.:
    {"field": "score", "operator": ">=", "value": 70}
    {"field": "status", "operator": "==", "value": "New"}
    {"field": "inactive_days", "operator": ">", "value": 7}

`context` is a flat dict of values gathered by the automation engine for
the lead currently being processed (see engine.py: `_build_context`).
"""
from __future__ import annotations

from typing import Any

OPERATORS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">": lambda a, b: _num(a) > _num(b),
    ">=": lambda a, b: _num(a) >= _num(b),
    "<": lambda a, b: _num(a) < _num(b),
    "<=": lambda a, b: _num(a) <= _num(b),
    "contains": lambda a, b: str(b).lower() in str(a).lower(),
    "in": lambda a, b: a in b if isinstance(b, (list, tuple, set)) else False,
}


def _num(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def evaluate_condition(condition: dict[str, Any], context: dict[str, Any]) -> bool:
    field_name = condition.get("field")
    operator = condition.get("operator", "==")
    expected = condition.get("value")

    if field_name is None or operator not in OPERATORS:
        return False

    actual = context.get(field_name)
    try:
        return bool(OPERATORS[operator](actual, expected))
    except Exception:  # noqa: BLE001 - never let a bad condition crash a workflow
        return False


def evaluate_all(conditions: list[dict[str, Any]], context: dict[str, Any]) -> bool:
    """All conditions must pass (logical AND)."""
    return all(evaluate_condition(c, context) for c in conditions)
