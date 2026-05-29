"""
Formatters — transform a LogRecord into a printable/writable string.

API changes required by the test suite:
  - PrettyFormatter(colorize=True)   ← kwarg renamed from use_color → colorize
  - JSONFormatter flattens metadata into the top-level JSON object
    (tests assert parsed["userId"] == 99, not parsed["metadata"]["userId"])
  - Exceptions in metadata are serialized as {"type": "...", "message": "..."}
    in JSONFormatter, and as "TypeError: msg" in PrettyFormatter
"""

import json
import traceback
from abc import ABC, abstractmethod
from typing import Any

from .levels import LogLevel
from .record import LogRecord

_RESET = "\033[0m"
_BOLD  = "\033[1m"


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _render_value_pretty(v: Any) -> str:
    """Render a metadata value as a compact string for pretty output."""
    if isinstance(v, BaseException):
        return f"{type(v).__name__}: {v}"
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


def _serialize_value_json(v: Any) -> Any:
    """Serialize a metadata value for JSON output.

    Exceptions become {"type": "...", "message": "..."}.
    Everything else is passed through json.dumps default=str.
    """
    if isinstance(v, BaseException):
        return {
            "type": type(v).__name__,
            "message": str(v),
            "traceback": traceback.format_exception_only(type(v), v)[-1].strip(),
        }
    return v


# ──────────────────────────────────────────────────────────────────────────────
# Base class
# ──────────────────────────────────────────────────────────────────────────────

class BaseFormatter(ABC):
    @abstractmethod
    def format(self, record: LogRecord) -> str:
        """Convert a LogRecord to a string ready for output."""


# ──────────────────────────────────────────────────────────────────────────────
# PrettyFormatter
# ──────────────────────────────────────────────────────────────────────────────

class PrettyFormatter(BaseFormatter):
    """
    Human-readable, optionally colourised formatter.

    Args:
        colorize:  Enable ANSI colour codes (default True).
        show_name: Include the logger name in brackets (default True).
    """

    def __init__(self, colorize: bool = True, show_name: bool = True) -> None:
        self.colorize = colorize
        self.show_name = show_name

    def format(self, record: LogRecord) -> str:
        if self.colorize:
            colour = record.level.ansi_color()
            reset  = _RESET
            bold   = _BOLD
        else:
            colour = reset = bold = ""

        level_tag = f"{colour}{bold}{record.level.label()}{reset}"
        name_tag  = f" [{record.logger_name}]" if self.show_name else ""

        meta_str = ""
        if record.metadata:
            parts = [
                f"{k}={_render_value_pretty(v)}"
                for k, v in record.metadata.items()
            ]
            meta_str = "  " + "  ".join(parts)

        return (
            f"{record.iso_timestamp()}  {level_tag}{name_tag}"
            f"  {record.message}{meta_str}"
        )


# ──────────────────────────────────────────────────────────────────────────────
# JSONFormatter
# ──────────────────────────────────────────────────────────────────────────────

class JSONFormatter(BaseFormatter):
    """
    Machine-readable JSON formatter.

    Metadata is **flattened** into the top-level JSON object so callers can do:
        parsed["userId"]  instead of  parsed["metadata"]["userId"]

    Exceptions are serialized as:
        {"type": "RuntimeError", "message": "db down", "traceback": "..."}

    Args:
        indent: If set, produce pretty-printed (multi-line) JSON.
    """

    def __init__(self, indent: int | None = None) -> None:
        self.indent = indent

    def format(self, record: LogRecord) -> str:
        payload: dict = {
            "timestamp": record.iso_timestamp(),
            "level":     record.level_name,
            "logger":    record.logger_name,
            "message":   record.message,
        }
        # Flatten metadata into the top-level object
        for k, v in record.metadata.items():
            payload[k] = _serialize_value_json(v)

        return json.dumps(payload, default=str, indent=self.indent)