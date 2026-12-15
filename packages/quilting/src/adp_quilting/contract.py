"""Shared input and JSON contract."""

import hashlib
import json
import re

DOMAIN = "quilting-patterns"
PROFILE = "center-panel-grid-eighth-inch-v1"
MAX_JSON_INTEGER = 2**53 - 1


class QuiltError(ValueError):
    def __init__(self, code, detail, **context):
        super().__init__(detail)
        self.record = {"code": code, "detail": detail, **context}


def reject(path, detail):
    raise QuiltError("invalid_input", detail, path=path)


def fields(value, expected, path):
    if not isinstance(value, dict) or value.keys() != set(expected.split()):
        reject(path, f"Expected an object with exactly these fields: {expected}.")


def identifier(value, path):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value):
        reject(path, "Expected a 1–128 character ASCII identifier.")


def integer(value, path, minimum=1):
    if type(value) is not int or not minimum <= value <= MAX_JSON_INTEGER:
        reject(path, f"Expected an integer between {minimum} and {MAX_JSON_INTEGER}.")


def reference(value, kind, path):
    if not isinstance(value, str) or not re.fullmatch(rf"{kind}_[0-9a-f]{{64}}", value):
        reject(path, f"Expected a {kind} reference.")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def ref(kind, value):
    return f"{kind}_{digest(value)}"


def parse_json(text):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                reject("$", f"Duplicate JSON field: {key}.")
            result[key] = value
        return result

    def invalid_number(value):
        reject("$", f"Only JSON integers are supported, got {value}.")

    try:
        return json.loads(
            text, object_pairs_hook=unique_object, parse_float=invalid_number, parse_constant=invalid_number,
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        if isinstance(exc, QuiltError):
            raise
        reject("$", f"Could not decode JSON: {exc}")
