from __future__ import annotations

import json
import logging

import pytest

from valuation import log
from valuation.config import LoggingCfg


def test_json_record_has_core_fields_and_hash(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup(LoggingCfg(format="json", level="INFO"))
    token = log.CURRENT_HASH_CTX.set("abc123def456")
    try:
        log.event(logging.getLogger("valuation.test"), "stage", name="curve", seconds=1.5)
    finally:
        log.CURRENT_HASH_CTX.reset(token)
    record = json.loads(capsys.readouterr().out.strip())
    assert record["event"] == "stage"
    assert record["config_hash"] == "abc123def456"
    assert record["name"] == "curve"
    assert record["level"] == "INFO"
    assert "ts" in record


def test_text_format_is_single_line(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup(LoggingCfg(format="text", level="INFO"))
    log.event(logging.getLogger("valuation.test"), "stage", name="curve")
    assert capsys.readouterr().out.strip() == "INFO stage name=curve"


def test_level_filters_records(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup(LoggingCfg(format="json", level="ERROR"))
    log.event(logging.getLogger("valuation.test"), "quiet")
    assert capsys.readouterr().out == ""
