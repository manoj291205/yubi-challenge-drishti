"""One-line JSON logging on stdlib `logging`; every record carries the active config hash."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from valuation.config import LoggingCfg

CURRENT_HASH_CTX: ContextVar[str] = ContextVar("config_hash", default="")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields: dict[str, Any] = getattr(record, "fields", {})
        payload = {
            **fields,
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            "config_hash": CURRENT_HASH_CTX.get(),
        }
        return json.dumps(payload, sort_keys=True, default=str)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields: dict[str, Any] = getattr(record, "fields", {})
        pairs = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
        return f"{record.levelname} {record.getMessage()} {pairs}".rstrip()


def setup(cfg: LoggingCfg) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if cfg.format == "json" else TextFormatter())
    root = logging.getLogger("valuation")
    root.handlers = [handler]
    root.setLevel(cfg.level)
    root.propagate = False


def event(
    logger: logging.Logger, message: str, severity: int = logging.INFO, **fields: Any
) -> None:
    logger.log(severity, message, extra={"fields": fields})
