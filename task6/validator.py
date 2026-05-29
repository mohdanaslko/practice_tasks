"""
FlexValidator — Core validation engine
Supports: string, number, email, url, date types
"""

import re
from datetime import datetime
from typing import Any

# ── Regex patterns ──────────────────────────────────────────────────────────
EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
)
URL_RE = re.compile(
    r"^(https?://)"
    r"("
        r"localhost"                            # localhost
        r"|(\d{1,3}\.){3}\d{1,3}"             # IPv4
        r"|([a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}"  # domain with TLD
    r")"
    r"(:\d+)?"                                 # optional port
    r"(/[^\s]*)?$"                             # optional path
)


# ── Per-type validators ──────────────────────────────────────────────────────

def _validate_string(value: Any, field: str, rules: dict) -> list[str]:
    errors: list[str] = []

    if not isinstance(value, str):
        errors.append(
            rules.get("messages", {}).get(
                "type", f"'{field}' must be a string."
            )
        )
        return errors  # can't apply length checks on a non-string

    min_len = rules.get("min")
    max_len = rules.get("max")

    if min_len is not None and len(value) < min_len:
        errors.append(
            rules.get("messages", {}).get(
                "min",
                f"'{field}' must be at least {min_len} character(s) long "
                f"(got {len(value)}).",
            )
        )
    if max_len is not None and len(value) > max_len:
        errors.append(
            rules.get("messages", {}).get(
                "max",
                f"'{field}' must be at most {max_len} character(s) long "
                f"(got {len(value)}).",
            )
        )
    return errors


def _validate_number(value: Any, field: str, rules: dict) -> list[str]:
    errors: list[str] = []

    if not isinstance(value, (int, float)) or isinstance(value, bool):
        errors.append(
            rules.get("messages", {}).get(
                "type", f"'{field}' must be a number."
            )
        )
        return errors

    min_val = rules.get("min")
    max_val = rules.get("max")

    if min_val is not None and value < min_val:
        errors.append(
            rules.get("messages", {}).get(
                "min",
                f"'{field}' must be >= {min_val} (got {value}).",
            )
        )
    if max_val is not None and value > max_val:
        errors.append(
            rules.get("messages", {}).get(
                "max",
                f"'{field}' must be <= {max_val} (got {value}).",
            )
        )
    return errors


def _validate_email(value: Any, field: str, rules: dict) -> list[str]:
    errors: list[str] = []

    if not isinstance(value, str):
        errors.append(
            rules.get("messages", {}).get(
                "type", f"'{field}' must be a string."
            )
        )
        return errors

    if not EMAIL_RE.match(value):
        errors.append(
            rules.get("messages", {}).get(
                "format",
                f"'{field}' must be a valid email address (got '{value}').",
            )
        )
    return errors


def _validate_url(value: Any, field: str, rules: dict) -> list[str]:
    errors: list[str] = []

    if not isinstance(value, str):
        errors.append(
            rules.get("messages", {}).get(
                "type", f"'{field}' must be a string."
            )
        )
        return errors

    if not URL_RE.match(value):
        errors.append(
            rules.get("messages", {}).get(
                "format",
                f"'{field}' must be a valid URL starting with http:// or "
                f"https:// (got '{value}').",
            )
        )
    return errors


def _validate_date(value: Any, field: str, rules: dict) -> list[str]:
    errors: list[str] = []

    if not isinstance(value, str):
        errors.append(
            rules.get("messages", {}).get(
                "type", f"'{field}' must be a string in ISO date format."
            )
        )
        return errors

    fmt = rules.get("format", "%Y-%m-%d")
    try:
        datetime.strptime(value, fmt)
    except ValueError:
        errors.append(
            rules.get("messages", {}).get(
                "format",
                f"'{field}' must be a valid date in format "
                f"'{fmt}' (got '{value}').",
            )
        )
    return errors


# ── Type dispatch map ────────────────────────────────────────────────────────

_TYPE_VALIDATORS = {
    "string": _validate_string,
    "number": _validate_number,
    "email":  _validate_email,
    "url":    _validate_url,
    "date":   _validate_date,
}


# ── Public API ───────────────────────────────────────────────────────────────

def validate(data: dict, schema: dict) -> dict:
    """
    Validate *data* against *schema*.

    Parameters
    ----------
    data   : dict  — the object to validate
    schema : dict  — field rules (see README for full spec)

    Returns
    -------
    { "valid": bool, "errors": list[str] }
    """
    errors: list[str] = []

    for field, rules in schema.items():
        field_type = rules.get("type", "string")
        required   = rules.get("required", False)
        value      = data.get(field)

        # ── Missing field ────────────────────────────────────────────────────
        if value is None or value == "":
            if required:
                errors.append(
                    rules.get("messages", {}).get(
                        "required",
                        f"'{field}' is required.",
                    )
                )
            continue  # nothing more to check for an absent optional field

        # ── Type-specific validation ─────────────────────────────────────────
        validator = _TYPE_VALIDATORS.get(field_type)
        if validator is None:
            errors.append(f"Unknown type '{field_type}' for field '{field}'.")
            continue

        errors.extend(validator(value, field, rules))

    return {"valid": len(errors) == 0, "errors": errors}