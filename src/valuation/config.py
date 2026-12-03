"""Typed, frozen configuration loaded from YAML, env overrides and an optional extra file.

Every tunable lives here and in config/default.yaml. Each leaf field declares its reload
class ("hot", "warm" or "cold") so the live-config API knows what a change costs.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CONFIG = Path("config/default.yaml")
ENV_PREFIX = "YUBI__"


class ConfigError(ValueError):
    pass


def _hot() -> dict[str, Any]:
    return {"reload": "hot"}


def _cold() -> dict[str, Any]:
    return {"reload": "cold"}


class Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RuntimeCfg(Section):
    serve: bool = Field(json_schema_extra=_cold())
    host: str = Field(json_schema_extra=_cold())
    port: int = Field(ge=1, le=65535, json_schema_extra=_cold())


class DataCfg(Section):
    source: Literal["dir", "synthetic"] = Field(json_schema_extra=_cold())
    dir: Path = Field(json_schema_extra=_cold())

    @field_serializer("dir")
    def _posix_dir(self, value: Path) -> str:
        return value.as_posix()


class LoggingCfg(Section):
    format: Literal["json", "text"] = Field(json_schema_extra=_hot())
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(json_schema_extra=_hot())


class PricingCfg(Section):
    compounding_per_year: int = Field(ge=1, le=12, json_schema_extra=_cold())
    settlement_lag_days: int = Field(ge=0, le=5, json_schema_extra=_cold())
    decimal_prec: int = Field(ge=15, le=60, json_schema_extra=_cold())
    round_dp: int = Field(ge=0, le=10, json_schema_extra=_cold())
    pre_aug2025_use_payment_date: bool = Field(json_schema_extra=_cold())


class SolverCfg(Section):
    lo: float = Field(json_schema_extra=_cold())
    hi: float = Field(json_schema_extra=_cold())
    price_tol: float = Field(gt=0, json_schema_extra=_cold())
    max_iter: int = Field(ge=1, le=500, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _bracket_is_ordered(self) -> SolverCfg:
        if not self.lo < self.hi:
            raise ValueError("solver.lo must be below solver.hi")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(frozen=True, extra="forbid")

    seed: int = Field(ge=0, json_schema_extra=_cold())
    runtime: RuntimeCfg
    data: DataCfg
    logging: LoggingCfg
    pricing: PricingCfg
    solver: SolverCfg

    @model_validator(mode="after")
    def _bracket_keeps_prices_defined(self) -> Settings:
        if self.solver.lo <= -self.pricing.compounding_per_year:
            raise ValueError("solver.lo must exceed -pricing.compounding_per_year")
        return self


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), Mapping):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _set_path(tree: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    node = tree
    for part in path[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise ConfigError(f"config path {'.'.join(path)} crosses a non-section value")
    node[path[-1]] = value


def env_overrides(env: Mapping[str, str]) -> dict[str, Any]:
    """`YUBI__section__key=value` as a nested dict, plus the DATA_DIR and PORT shortcuts.

    YUBI__ values are parsed as YAML scalars so "0.05" becomes a float and "[0, 5]" a list;
    DATA_DIR stays a plain string and PORT an int.
    """
    tree: dict[str, Any] = {}
    if env.get("DATA_DIR"):
        _set_path(tree, ("data", "dir"), env["DATA_DIR"])
    if env.get("PORT"):
        _set_path(tree, ("runtime", "port"), int(env["PORT"]))
    for name in sorted(env):
        if name.startswith(ENV_PREFIX):
            parts = tuple(name[len(ENV_PREFIX) :].split("__"))
            if not all(parts):
                raise ConfigError(f"malformed env override {name}")
            _set_path(tree, parts, yaml.safe_load(env[name]))
    return tree


def _read_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ConfigError(f"{path} must hold a mapping at the top level")
    return loaded


def load_settings(
    yaml_path: Path, env: Mapping[str, str], config_file: Path | None = None
) -> Settings:
    """Load order (last wins): default YAML, env overrides, then CONFIG_FILE."""
    raw = deep_merge(_read_yaml(yaml_path), env_overrides(env))
    if config_file is not None:
        raw = deep_merge(raw, _read_yaml(config_file))
    return Settings.model_validate(raw)


def config_hash(settings: Settings) -> str:
    canonical = json.dumps(settings.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def settings_from_env(env: Mapping[str, str]) -> Settings:
    config_file = env.get("CONFIG_FILE")
    return load_settings(DEFAULT_CONFIG, env, Path(config_file) if config_file else None)
