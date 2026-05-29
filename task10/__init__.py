"""
task10 — PyLogger package.

All public symbols are importable directly from this package:

    from task10 import (
        Logger,
        LogLevel,
        LogRecord,
        PrettyFormatter,
        JSONFormatter,
        ConsoleTransport,
        FileTransport,
        RotatingFileTransport,
    )
"""

from .levels import LogLevel
from .record import LogRecord
from .formatters import BaseFormatter, PrettyFormatter, JSONFormatter
from .transports import BaseTransport, ConsoleTransport, FileTransport, RotatingFileTransport
from .logger import Logger

__all__ = [
    "Logger",
    "LogLevel",
    "LogRecord",
    "BaseFormatter",
    "PrettyFormatter",
    "JSONFormatter",
    "BaseTransport",
    "ConsoleTransport",
    "FileTransport",
    "RotatingFileTransport",
]

__version__ = "1.0.0"