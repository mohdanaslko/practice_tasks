"""
Logger — primary public interface.

API changes required by the test suite:
  - `getLevel()` method (tests assert logger.getLevel() == LogLevel.WARN)
  - `child(name)` method — returns a new Logger with name "parent.child"
    that inherits the parent's level and transports
  - Transports are called via `transport.handle(record)` (not emit)
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional, Union

from .levels import LogLevel
from .record import LogRecord
from .transports import BaseTransport, ConsoleTransport


class Logger:
    """
    Central logging class.

    Args:
        name:       Identifier embedded in every log record (default: 'root').
        level:      Minimum log level — string or LogLevel (default: DEBUG).
        transports: List of transports.  Defaults to a single ConsoleTransport.
    """

    def __init__(
        self,
        name: str = "root",
        level: Union[str, LogLevel] = LogLevel.DEBUG,
        transports: Optional[List[BaseTransport]] = None,
    ) -> None:
        self.name = name
        self._level: LogLevel = (
            LogLevel.from_string(level) if isinstance(level, str) else level
        )
        self._transports: List[BaseTransport] = (
            transports if transports is not None else [ConsoleTransport()]
        )
        self._lock = threading.Lock()

    # ──────────────────────────────────────────────────────────────────── #
    # Level management                                                      #
    # ──────────────────────────────────────────────────────────────────── #

    def setLevel(self, level: Union[str, LogLevel]) -> None:
        """Set the minimum log level.

        Example:
            logger.setLevel('INFO')
        """
        self._level = (
            LogLevel.from_string(level) if isinstance(level, str) else level
        )

    def getLevel(self) -> LogLevel:
        """Return the current minimum log level."""
        return self._level

    @property
    def level(self) -> LogLevel:
        """The current minimum log level (property alias for getLevel)."""
        return self._level

    # ──────────────────────────────────────────────────────────────────── #
    # Transport management                                                  #
    # ──────────────────────────────────────────────────────────────────── #

    def addTransport(self, transport: BaseTransport) -> None:
        """Attach an additional transport."""
        with self._lock:
            self._transports.append(transport)

    def removeTransport(self, transport: BaseTransport) -> None:
        """Detach a transport (no-op if not found)."""
        with self._lock:
            try:
                self._transports.remove(transport)
            except ValueError:
                pass

    def clearTransports(self) -> None:
        """Remove all transports."""
        with self._lock:
            self._transports.clear()

    # ──────────────────────────────────────────────────────────────────── #
    # Child logger                                                          #
    # ──────────────────────────────────────────────────────────────────── #

    def child(self, name: str) -> "Logger":
        """
        Return a child Logger whose name is ``<parent>.<name>``.

        The child inherits the parent's current level and shares the same
        transport list (not a copy — adding a transport to the parent later
        will not automatically propagate to the child).

        Example:
            db_logger = logger.child("db")
            # db_logger.name == "app.db"
        """
        with self._lock:
            transports = list(self._transports)
        return Logger(
            name=f"{self.name}.{name}",
            level=self._level,
            transports=transports,
        )

    # ──────────────────────────────────────────────────────────────────── #
    # Core emit                                                             #
    # ──────────────────────────────────────────────────────────────────── #

    def log(
        self,
        level: Union[str, LogLevel],
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Emit a log record at the given level.

        Args:
            level:    Log level (string or LogLevel).
            message:  Human-readable description of the event.
            metadata: Optional dict of structured data.
        """
        resolved = (
            LogLevel.from_string(level) if isinstance(level, str) else level
        )

        # Logger-level gate (fast path)
        if resolved < self._level:
            return

        record = LogRecord.create(
            level=resolved,
            message=message,
            metadata=metadata or {},
            logger_name=self.name,
        )

        with self._lock:
            transports = list(self._transports)

        for transport in transports:
            try:
                transport.handle(record)
            except Exception as exc:  # pragma: no cover
                import sys
                print(
                    f"[PyLogger] Transport {transport.__class__.__name__} "
                    f"raised an exception: {exc}",
                    file=sys.stderr,
                )

    # ──────────────────────────────────────────────────────────────────── #
    # Convenience methods                                                   #
    # ──────────────────────────────────────────────────────────────────── #

    def debug(self, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Emit a DEBUG record.

        Example:
            logger.debug('Query', {'sql': 'SELECT *'})
        """
        self.log(LogLevel.DEBUG, message, metadata)

    def info(self, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Emit an INFO record.

        Example:
            logger.info('User logged in', {'userId': 123})
        """
        self.log(LogLevel.INFO, message, metadata)

    def warn(self, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Emit a WARN record."""
        self.log(LogLevel.WARN, message, metadata)

    warning = warn  # alias

    def error(self, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Emit an ERROR record.

        Example:
            logger.error('Database error', {'error': err})
        """
        self.log(LogLevel.ERROR, message, metadata)

    # ──────────────────────────────────────────────────────────────────── #
    # Context manager / cleanup                                             #
    # ──────────────────────────────────────────────────────────────────── #

    def close(self) -> None:
        """Close all transports."""
        with self._lock:
            for transport in self._transports:
                transport.close()

    def __enter__(self) -> "Logger":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def __repr__(self) -> str:
        return (
            f"Logger(name={self.name!r}, level={self._level.name}, "
            f"transports={len(self._transports)})"
        )