"""JSON Schema argument validation, using the standard `jsonschema` library."""

from __future__ import annotations

from jsonschema import Draft7Validator


def validate_arguments(schema: dict, arguments: dict) -> list[str]:
    validator = Draft7Validator(schema)
    errors = []
    for err in validator.iter_errors(arguments):
        location = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{location}: {err.message}")
    return errors
