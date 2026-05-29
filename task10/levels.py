"""
Log levels for PyLogger.
"""

from enum import IntEnum


class LogLevel(IntEnum):
    """Enumeration of supported log levels in ascending severity order."""

    DEBUG = 10
    INFO = 20
    WARN = 30
    ERROR = 40

    @classmethod
    def from_string(cls, level: str) -> "LogLevel":
        """
        Parse a log level from a string (case-insensitive).

        Raises:
            ValueError: If the string does not match any known level.
        """
        mapping = {
            "DEBUG":   cls.DEBUG,
            "INFO":    cls.INFO,
            "WARN":    cls.WARN,
            "WARNING": cls.WARN,
            "ERROR":   cls.ERROR,
        }
        key = level.upper().strip()
        if key not in mapping:
            raise ValueError(
                f"Unknown log level: '{level}'. "
                f"Valid levels: {list(mapping.keys())}"
            )
        return mapping[key]

    def label(self) -> str:
        """Fixed-width label string for aligned pretty output (e.g. 'WARN ')."""
        return f"{self.name:<5}"

    def ansi_color(self) -> str:
        """ANSI escape code for this level's colour."""
        colours = {
            LogLevel.DEBUG: "\033[36m",   # cyan
            LogLevel.INFO:  "\033[32m",   # green
            LogLevel.WARN:  "\033[33m",   # yellow
            LogLevel.ERROR: "\033[31m",   # red
        }
        return colours[self]

    def __str__(self) -> str:
        return self.name