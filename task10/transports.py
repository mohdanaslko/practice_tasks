"""
Transports — destinations where formatted log strings are written.

API changes required by the test suite:
  - Public method is `handle(record)` (not `emit`)
  - `RotatingFileTransport` is a separate, exported class
  - File is not created until the first record is written (so
    test_below_min_level_not_written can assert `not log_file.exists()`)
  - Path.replace() used instead of Path.rename() for Windows compatibility
"""

import sys
import threading
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from .formatters import BaseFormatter, PrettyFormatter, JSONFormatter
from .levels import LogLevel
from .record import LogRecord


# ──────────────────────────────────────────────────────────────────────────────
# Base transport
# ──────────────────────────────────────────────────────────────────────────────

class BaseTransport(ABC):
    """
    Abstract base for all transports.

    Args:
        formatter: Serialises LogRecords to strings.
        min_level: Records below this level are silently ignored.
    """

    def __init__(
        self,
        formatter: Optional[BaseFormatter] = None,
        min_level: Optional[LogLevel] = None,
    ) -> None:
        self.formatter: BaseFormatter = formatter or PrettyFormatter()
        self.min_level: Optional[LogLevel] = min_level

    def handle(self, record: LogRecord) -> None:
        """Public entry point — filters by min_level then calls emit()."""
        if self.min_level is not None and record.level < self.min_level:
            return
        self.emit(record)

    def emit(self, record: LogRecord) -> None:
        """Format and write the record."""
        self._write(self.formatter.format(record))

    @abstractmethod
    def _write(self, line: str) -> None:
        """Write a formatted string to the underlying sink."""

    def close(self) -> None:
        """Release held resources (override as needed)."""

    def __enter__(self) -> "BaseTransport":
        return self

    def __exit__(self, *_) -> None:
        self.close()


# ──────────────────────────────────────────────────────────────────────────────
# Console transport
# ──────────────────────────────────────────────────────────────────────────────

class ConsoleTransport(BaseTransport):
    """
    Writes to stdout (DEBUG/INFO/WARN) or stderr (ERROR+).

    Args:
        formatter:        Default: PrettyFormatter with colour.
        min_level:        Per-transport level filter.
        stderr_threshold: Records at or above this level go to stderr.
    """

    def __init__(
        self,
        formatter: Optional[BaseFormatter] = None,
        min_level: Optional[LogLevel] = None,
        stderr_threshold: LogLevel = LogLevel.ERROR,
    ) -> None:
        super().__init__(formatter=formatter, min_level=min_level)
        self.stderr_threshold = stderr_threshold

    def _write(self, line: str) -> None:
        print(line, flush=True)

    def emit(self, record: LogRecord) -> None:
        line   = self.formatter.format(record)
        stream = sys.stderr if record.level >= self.stderr_threshold else sys.stdout
        print(line, file=stream, flush=True)


# ──────────────────────────────────────────────────────────────────────────────
# File transport
# ──────────────────────────────────────────────────────────────────────────────

class FileTransport(BaseTransport):
    """
    Appends log records to a file.

    The file (and any missing parent directories) is created lazily on the
    first write, so a transport with a min_level filter that suppresses every
    record will never create the file.

    Args:
        filepath:  Destination path.
        formatter: Default: JSONFormatter.
        min_level: Per-transport level filter.
        encoding:  File encoding (default 'utf-8').
    """

    def __init__(
        self,
        filepath: str | Path,
        formatter: Optional[BaseFormatter] = None,
        min_level: Optional[LogLevel] = None,
        encoding: str = "utf-8",
    ) -> None:
        super().__init__(formatter=formatter or JSONFormatter(), min_level=min_level)
        self.filepath = Path(filepath)
        self.encoding = encoding
        self._lock    = threading.Lock()
        self._file    = None  # opened lazily on first write

    def _ensure_open(self) -> None:
        if self._file is None:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            self._file = open(self.filepath, "a", encoding=self.encoding)

    def _write(self, line: str) -> None:
        with self._lock:
            self._ensure_open()
            self._file.write(line + "\n")
            self._file.flush()

    def close(self) -> None:
        with self._lock:
            if self._file and not self._file.closed:
                self._file.close()

    def __del__(self) -> None:
        self.close()


# ──────────────────────────────────────────────────────────────────────────────
# Rotating file transport
# ──────────────────────────────────────────────────────────────────────────────

class RotatingFileTransport(BaseTransport):
    """
    Like FileTransport but rotates when the file exceeds ``max_bytes``.

    Rotation renames:  app.log → app.log.1 → app.log.2 … up to backup_count.
    Uses Path.replace() (not rename()) so it works on Windows without
    raising FileExistsError when the destination already exists.

    Args:
        filepath:     Destination path.
        max_bytes:    Rotate when file size reaches this many bytes (0 = never).
        backup_count: How many rotated files to keep.
        formatter:    Default: JSONFormatter.
        min_level:    Per-transport level filter.
        encoding:     File encoding (default 'utf-8').
    """

    def __init__(
        self,
        filepath: str | Path,
        max_bytes: int = 0,
        backup_count: int = 3,
        formatter: Optional[BaseFormatter] = None,
        min_level: Optional[LogLevel] = None,
        encoding: str = "utf-8",
    ) -> None:
        super().__init__(formatter=formatter or JSONFormatter(), min_level=min_level)
        self.filepath     = Path(filepath)
        self.max_bytes    = max_bytes
        self.backup_count = backup_count
        self.encoding     = encoding
        self._lock        = threading.Lock()
        self._file        = None  # opened lazily

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    def _ensure_open(self) -> None:
        if self._file is None:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            self._file = open(self.filepath, "a", encoding=self.encoding)

    def _should_rotate(self) -> bool:
        if self.max_bytes <= 0 or self._file is None:
            return False
        return self._file.tell() >= self.max_bytes

    def _rotate(self) -> None:
        """
        Rotate: close current file, shift backups, rename current → .1.

        Uses Path.replace() so that renaming onto an existing destination
        succeeds on Windows (os.rename / Path.rename raise FileExistsError
        on Windows when the destination already exists).
        """
        self._file.close()
        self._file = None

        # Shift existing backups high → low to avoid clobbering
        for i in range(self.backup_count - 1, 0, -1):
            src = Path(f"{self.filepath}.{i}")
            dst = Path(f"{self.filepath}.{i + 1}")
            if src.exists():
                src.replace(dst)  # overwrites dst atomically on all platforms

        # Rename active log → .1
        if self.filepath.exists():
            self.filepath.replace(f"{self.filepath}.1")

        self._ensure_open()

    # ------------------------------------------------------------------ #
    # BaseTransport implementation                                         #
    # ------------------------------------------------------------------ #

    def _write(self, line: str) -> None:
        with self._lock:
            self._ensure_open()
            if self._should_rotate():
                self._rotate()
            self._file.write(line + "\n")
            self._file.flush()

    def close(self) -> None:
        with self._lock:
            if self._file and not self._file.closed:
                self._file.close()

    def __del__(self) -> None:
        self.close()