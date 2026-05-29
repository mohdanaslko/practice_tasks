"""
LogRecord — canonical structure passed between logger, formatters, and transports.

Key differences from earlier version:
  - Uses a classmethod `LogRecord.create(...)` factory (tests call this directly)
  - `iso_timestamp()` is a method, not a property
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .levels import LogLevel


@dataclass
class LogRecord:
    """
    Immutable snapshot of a single log event.

    Always construct via the factory:
        record = LogRecord.create(LogLevel.INFO, "hello", {"userId": 1})
    """

    level: LogLevel
    message: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    logger_name: str = "root"

    # ------------------------------------------------------------------ #
    # Factory                                                               #
    # ------------------------------------------------------------------ #

    @classmethod
    def create(
        cls,
        level: LogLevel,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        logger_name: str = "root",
    ) -> "LogRecord":
        """Create a new LogRecord with the current UTC timestamp."""
        return cls(
            level=level,
            message=message,
            metadata=metadata or {},
            logger_name=logger_name,
        )

    # ------------------------------------------------------------------ #
    # Accessors                                                             #
    # ------------------------------------------------------------------ #

    def iso_timestamp(self) -> str:
        """ISO-8601 timestamp string with millisecond precision, e.g. '2024-01-15T12:00:00.123Z'."""
        return self.timestamp.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    @property
    def level_name(self) -> str:
        """String name of the level (e.g. 'INFO')."""
        return self.level.name