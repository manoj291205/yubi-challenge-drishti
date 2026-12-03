from __future__ import annotations

import pytest
from hypothesis import HealthCheck, settings

from valuation.config import DEFAULT_CONFIG, Settings, load_settings

settings.register_profile("ci", max_examples=50, deadline=None, derandomize=True)
settings.register_profile(
    "deep", max_examples=1000, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
settings.load_profile("ci")


@pytest.fixture(scope="session")
def cfg() -> Settings:
    return load_settings(DEFAULT_CONFIG, {})
