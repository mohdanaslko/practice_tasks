import json
import os
import time
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

from task10 import (
    JSONFormatter,
    Logger,
    LogLevel,
    PrettyFormatter,
    ConsoleTransport,
    FileTransport,
    RotatingFileTransport,
)
from .record import LogRecord


# ═══════════════════════════════════════════════════════════════════════════════
# LogLevel tests
# ══════════════════════


class TestLogLevel:
    def test_ordering(self):
        assert LogLevel.DEBUG < LogLevel.INFO < LogLevel.WARN < LogLevel.ERROR

    def test_from_string_case_insensitive(self):
        assert LogLevel.from_string("info")  == LogLevel.INFO
        assert LogLevel.from_string("INFO")  == LogLevel.INFO
        assert LogLevel.from_string("Info")  == LogLevel.INFO
        assert LogLevel.from_string("WARN")  == LogLevel.WARN
        assert LogLevel.from_string("WARNING") == LogLevel.WARN

    def test_from_string_invalid_raises(self):
        with pytest.raises(ValueError, match="Unknown log level"):
            LogLevel.from_string("VERBOSE")

    def test_label_alignment(self):
        for level in LogLevel:
            assert isinstance(level.label(), str)

    def test_ansi_color_returns_string(self):
        for level in LogLevel:
            assert level.ansi_color().startswith("\033[")


# ═══════════════════════════════════════════════════════════════════════════════
# LogRecord tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestLogRecord:
    def test_create_sets_timestamp(self):
        record = LogRecord.create(LogLevel.INFO, "hello")
        assert record.timestamp is not None

    def test_create_defaults(self):
        record = LogRecord.create(LogLevel.DEBUG, "msg")
        assert record.metadata == {}
        assert record.logger_name == "root"

    def test_iso_timestamp_format(self):
        record = LogRecord.create(LogLevel.INFO, "x")
        ts = record.iso_timestamp()
        assert ts.endswith("Z")
        assert "T" in ts


# ═══════════════════════════════════════════════════════════════════════════════
# PrettyFormatter tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestPrettyFormatter:
    def _record(self, level=LogLevel.INFO, msg="test", meta=None):
        return LogRecord.create(level, msg, meta, logger_name="test")

    def test_contains_message(self):
        fmt = PrettyFormatter(colorize=False)
        out = fmt.format(self._record(msg="hello world"))
        assert "hello world" in out

    def test_contains_level_label(self):
        fmt = PrettyFormatter(colorize=False)
        out = fmt.format(self._record(level=LogLevel.WARN))
        assert "WARN" in out

    def test_contains_logger_name(self):
        fmt = PrettyFormatter(colorize=False)
        out = fmt.format(self._record())
        assert "[test]" in out

    def test_metadata_key_value(self):
        fmt = PrettyFormatter(colorize=False)
        out = fmt.format(self._record(meta={"userId": 123}))
        assert "userId=123" in out

    def test_exception_in_metadata(self):
        fmt = PrettyFormatter(colorize=False)
        err = ValueError("something broke")
        out = fmt.format(self._record(meta={"error": err}))
        assert "ValueError" in out
        assert "something broke" in out

    def test_colorize_includes_ansi(self):
        fmt = PrettyFormatter(colorize=True)
        out = fmt.format(self._record())
        assert "\033[" in out


# ═══════════════════════════════════════════════════════════════════════════════
# JSONFormatter tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestJSONFormatter:
    def _record(self, level=LogLevel.ERROR, msg="boom", meta=None):
        return LogRecord.create(level, msg, meta, logger_name="svc")

    def test_valid_json(self):
        fmt = JSONFormatter()
        out = fmt.format(self._record())
        parsed = json.loads(out)
        assert isinstance(parsed, dict)

    def test_required_keys(self):
        fmt = JSONFormatter()
        parsed = json.loads(fmt.format(self._record()))
        for key in ("timestamp", "level", "logger", "message"):
            assert key in parsed

    def test_metadata_flattened(self):
        fmt = JSONFormatter()
        parsed = json.loads(fmt.format(self._record(meta={"userId": 99})))
        assert parsed["userId"] == 99

    def test_exception_serialized(self):
        fmt = JSONFormatter()
        err = RuntimeError("db down")
        parsed = json.loads(fmt.format(self._record(meta={"error": err})))
        assert parsed["error"]["type"] == "RuntimeError"
        assert "db down" in parsed["error"]["message"]

    def test_indent_option(self):
        fmt = JSONFormatter(indent=2)
        out = fmt.format(self._record())
        assert "\n" in out  # multi-line when indented


# ═══════════════════════════════════════════════════════════════════════════════
# ConsoleTransport tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestConsoleTransport:
    def _record(self, level):
        return LogRecord.create(level, "msg", logger_name="root")

    def test_debug_goes_to_stdout(self):
        transport = ConsoleTransport(formatter=PrettyFormatter(colorize=False))
        with patch("sys.stdout", new_callable=StringIO) as mock_out:
            transport.handle(self._record(LogLevel.DEBUG))
            assert "msg" in mock_out.getvalue()

    def test_error_goes_to_stderr(self):
        transport = ConsoleTransport(formatter=PrettyFormatter(colorize=False))
        with patch("sys.stderr", new_callable=StringIO) as mock_err:
            transport.handle(self._record(LogLevel.ERROR))
            assert "msg" in mock_err.getvalue()

    def test_below_min_level_suppressed(self):
        transport = ConsoleTransport(
            formatter=PrettyFormatter(colorize=False),
            min_level=LogLevel.WARN,
        )
        with patch("sys.stdout", new_callable=StringIO) as mock_out:
            transport.handle(self._record(LogLevel.DEBUG))
            assert mock_out.getvalue() == ""


# ═══════════════════════════════════════════════════════════════════════════════
# FileTransport tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestFileTransport:
    def test_writes_to_file(self, tmp_path):
        log_file = tmp_path / "app.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        record = LogRecord.create(LogLevel.INFO, "written to file", {"k": "v"})
        transport.handle(record)

        content = log_file.read_text()
        parsed = json.loads(content.strip())
        assert parsed["message"] == "written to file"
        assert parsed["k"] == "v"

    def test_appends_multiple_lines(self, tmp_path):
        log_file = tmp_path / "multi.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        for i in range(5):
            transport.handle(LogRecord.create(LogLevel.INFO, f"line {i}"))

        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 5

    def test_creates_parent_dirs(self, tmp_path):
        nested = tmp_path / "a" / "b" / "c" / "app.log"
        transport = FileTransport(nested)
        transport.handle(LogRecord.create(LogLevel.DEBUG, "nested"))
        assert nested.exists()

    def test_below_min_level_not_written(self, tmp_path):
        log_file = tmp_path / "filtered.log"
        transport = FileTransport(log_file, min_level=LogLevel.ERROR)
        transport.handle(LogRecord.create(LogLevel.DEBUG, "ignored"))
        assert not log_file.exists()


# ═══════════════════════════════════════════════════════════════════════════════
# RotatingFileTransport tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestRotatingFileTransport:
    def test_rotates_when_limit_exceeded(self, tmp_path):
        log_file = tmp_path / "rotate.log"
        # Very small limit so rotation triggers quickly
        transport = RotatingFileTransport(
            log_file, max_bytes=200, backup_count=3, formatter=JSONFormatter()
        )
        for i in range(20):
            transport.handle(LogRecord.create(LogLevel.INFO, f"rotation test {i}"))

        # At least one backup should exist
        backups = list(tmp_path.glob("rotate.log.*"))
        assert len(backups) >= 1

    def test_respects_backup_count(self, tmp_path):
        log_file = tmp_path / "rotate.log"
        transport = RotatingFileTransport(
            log_file, max_bytes=50, backup_count=2, formatter=JSONFormatter()
        )
        for i in range(50):
            transport.handle(LogRecord.create(LogLevel.INFO, f"msg {i:03d}"))

        backups = list(tmp_path.glob("rotate.log.*"))
        # backup_count=2 means at most .1 and .2
        indices = [int(b.suffix.lstrip(".")) for b in backups]
        assert max(indices) <= 2


# ═══════════════════════════════════════════════════════════════════════════════
# Logger class tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestLogger:
    # ── setLevel ──────────────────────────────────────────────────────────────

    def test_setLevel_string(self):
        logger = Logger()
        logger.setLevel("WARN")
        assert logger.getLevel() == LogLevel.WARN

    def test_setLevel_enum(self):
        logger = Logger()
        logger.setLevel(LogLevel.ERROR)
        assert logger.getLevel() == LogLevel.ERROR

    def test_setLevel_invalid_raises(self):
        logger = Logger()
        with pytest.raises(ValueError):
            logger.setLevel("CRITICAL")

    # ── level filtering ───────────────────────────────────────────────────────

    def test_messages_below_level_suppressed(self, tmp_path):
        log_file = tmp_path / "level_filter.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(name="test", level="WARN", transports=[transport])
        logger.debug("should be suppressed")
        logger.info("also suppressed")
        logger.warn("this passes")
        logger.error("this passes too")

        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 2
        levels = [json.loads(l)["level"] for l in lines]
        assert "DEBUG" not in levels
        assert "INFO" not in levels

    # ── convenience methods ───────────────────────────────────────────────────

    def test_info_method(self, tmp_path):
        log_file = tmp_path / "info.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(transports=[transport])
        logger.info("User logged in", {"userId": 123})
        parsed = json.loads(log_file.read_text().strip())
        assert parsed["level"] == "INFO"
        assert parsed["userId"] == 123

    def test_error_method_with_exception(self, tmp_path):
        log_file = tmp_path / "error.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(transports=[transport])
        err = ConnectionError("timeout")
        logger.error("Database error", {"error": err})
        parsed = json.loads(log_file.read_text().strip())
        assert parsed["level"] == "ERROR"
        assert parsed["error"]["type"] == "ConnectionError"

    def test_debug_method(self, tmp_path):
        log_file = tmp_path / "debug.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(transports=[transport])
        logger.debug("Query", {"sql": "SELECT *"})
        parsed = json.loads(log_file.read_text().strip())
        assert parsed["level"] == "DEBUG"
        assert parsed["sql"] == "SELECT *"

    def test_warn_and_warning_alias(self, tmp_path):
        log_file = tmp_path / "warn.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(transports=[transport])
        logger.warn("first")
        logger.warning("second")
        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 2

    # ── multiple transports ───────────────────────────────────────────────────

    def test_multiple_transports_all_receive(self, tmp_path):
        f1 = tmp_path / "t1.log"
        f2 = tmp_path / "t2.log"
        t1 = FileTransport(f1, formatter=JSONFormatter())
        t2 = FileTransport(f2, formatter=JSONFormatter())
        logger = Logger(transports=[t1, t2])
        logger.info("broadcast")
        assert "broadcast" in f1.read_text()
        assert "broadcast" in f2.read_text()

    def test_addTransport(self, tmp_path):
        logger = Logger(transports=[])
        log_file = tmp_path / "added.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger.addTransport(transport)
        logger.info("added transport works")
        assert log_file.exists()

    def test_removeTransport(self, tmp_path):
        log_file = tmp_path / "removed.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        logger = Logger(transports=[transport])
        logger.removeTransport(transport)
        logger.info("should not appear")
        assert not log_file.exists()

    # ── child logger ──────────────────────────────────────────────────────────

    def test_child_name_prefixed(self, tmp_path):
        log_file = tmp_path / "child.log"
        transport = FileTransport(log_file, formatter=JSONFormatter())
        parent = Logger(name="app", transports=[transport])
        child  = parent.child("db")
        child.info("child message")
        parsed = json.loads(log_file.read_text().strip())
        assert parsed["logger"] == "app.db"

    def test_child_inherits_level(self):
        parent = Logger(name="parent", level="ERROR")
        child  = parent.child("sub")
        assert child.getLevel() == LogLevel.ERROR

    # ── repr ──────────────────────────────────────────────────────────────────

    def test_repr(self):
        logger = Logger(name="myapp")
        r = repr(logger)
        assert "myapp" in r
        assert "Logger(" in r


# ═══════════════════════════════════════════════════════════════════════════════
# Integration test — the exact API from the spec
# ═══════════════════════════════════════════════════════════════════════════════

class TestSpecAPI:
    """Verifies the exact call signatures specified in the requirements."""

    def test_spec_api(self, tmp_path):
        log_file = tmp_path / "spec.log"
        logger = Logger(
            transports=[FileTransport(log_file, formatter=JSONFormatter())]
        )

        # From spec:
        logger.setLevel("INFO")
        logger.info("User logged in", {"userId": 123})

        err = Exception("connection refused")
        logger.error("Database error", {"error": err})

        logger.debug("Query", {"sql": "SELECT *"})  # suppressed (below INFO)

        lines = log_file.read_text().strip().splitlines()
        # debug must be suppressed
        assert len(lines) == 2

        info_rec  = json.loads(lines[0])
        error_rec = json.loads(lines[1])

        assert info_rec["level"]   == "INFO"
        assert info_rec["userId"]  == 123

        assert error_rec["level"]  == "ERROR"
        assert "connection refused" in error_rec["error"]["message"]