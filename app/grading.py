"""Grading helpers: compare program output with expected values."""

from __future__ import annotations

import json
import math

FLOAT_TOLERANCE = 1e-6


def _is_bool(token: str) -> bool:
    return token in {"True", "False"}


def _numbers_match(expected: float, actual: float) -> bool:
    if isinstance(expected, int) and isinstance(actual, int):
        return expected == actual
    expected_number = float(expected)
    actual_number = float(actual)
    if math.isnan(expected_number) or math.isnan(actual_number):
        return False
    if math.isinf(expected_number) or math.isinf(actual_number):
        return expected_number == actual_number
    tolerance = FLOAT_TOLERANCE * max(1.0, abs(expected_number))
    return abs(expected_number - actual_number) <= tolerance


def _json_values_match(expected: object, actual: object) -> bool:
    """Compare decoded JSON values structurally, preserving string whitespace."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected == actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return _numbers_match(expected, actual)
    if isinstance(expected, str) or isinstance(actual, str):
        return isinstance(expected, str) and isinstance(actual, str) and expected == actual
    if expected is None or actual is None:
        return expected is None and actual is None
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(
            _json_values_match(left, right) for left, right in zip(expected, actual)
        )
    if isinstance(expected, dict) and isinstance(actual, dict):
        return expected.keys() == actual.keys() and all(
            _json_values_match(expected[key], actual[key]) for key in expected
        )
    return False


def tokens_match(expected: str, actual: str) -> bool:
    """Compare whitespace-separated tokens, tolerating float formatting."""
    expected_tokens = expected.split()
    actual_tokens = actual.split()
    if len(expected_tokens) != len(actual_tokens):
        return False
    for exp, got in zip(expected_tokens, actual_tokens):
        if _is_bool(exp):
            if exp != got:
                return False
            continue
        try:
            exp_number = float(exp)
        except ValueError:
            if exp != got:
                return False
            continue
        try:
            got_number = float(got)
        except ValueError:
            return False
        if math.isnan(exp_number) or math.isnan(got_number):
            return False
        if math.isinf(exp_number) or math.isinf(got_number):
            if exp_number != got_number:
                return False
            continue
        tolerance = FLOAT_TOLERANCE * max(1.0, abs(exp_number))
        if abs(exp_number - got_number) > tolerance:
            return False
    return True


def _without_debug(text: str) -> str:
    """Ignore explicitly marked debug lines printed by the student."""
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("DEBUG:")
    )


def compare_output(expected: str, actual: str, *, json_mode: bool = False) -> bool:
    cleaned = _without_debug(actual).strip()
    if json_mode:
        try:
            expected_value = json.loads(expected)
        except ValueError:
            pass
        else:
            try:
                actual_value = json.loads(cleaned)
                return _json_values_match(expected_value, actual_value)
            except (ValueError, RecursionError, OverflowError):
                return False
    return tokens_match(expected, cleaned)
