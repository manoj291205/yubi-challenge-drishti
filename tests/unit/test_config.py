from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from valuation.config import (
    DEFAULT_CONFIG,
    ConfigError,
    Section,
    Settings,
    config_hash,
    deep_merge,
    env_overrides,
    load_settings,
)


def test_default_config_loads() -> None:
    settings = load_settings(DEFAULT_CONFIG, {})
    assert settings.data.source == "dir"
    assert settings.data.dir == Path("data/sample")


def test_unknown_top_level_key_raises_I18(tmp_path: Path) -> None:
    extra = tmp_path / "extra.yaml"
    extra.write_text("not_a_section: 1\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="not_a_section"):
        load_settings(DEFAULT_CONFIG, {}, extra)


def test_unknown_nested_key_raises_I18() -> None:
    with pytest.raises(ValidationError, match="colour"):
        load_settings(DEFAULT_CONFIG, {"YUBI__logging__colour": "red"})


def test_invalid_value_raises() -> None:
    with pytest.raises(ValidationError):
        load_settings(DEFAULT_CONFIG, {"YUBI__data__source": "ftp"})


def test_settings_are_frozen() -> None:
    settings = load_settings(DEFAULT_CONFIG, {})
    with pytest.raises(ValidationError):
        settings.seed = 1  # type: ignore[misc]


def test_load_order_yaml_then_env_then_config_file(tmp_path: Path) -> None:
    env = {"YUBI__logging__level": "DEBUG", "YUBI__seed": "7"}
    assert load_settings(DEFAULT_CONFIG, env).seed == 7
    extra = tmp_path / "extra.yaml"
    extra.write_text("seed: 11\n", encoding="utf-8")
    settings = load_settings(DEFAULT_CONFIG, env, extra)
    assert settings.seed == 11
    assert settings.logging.level == "DEBUG"


def test_env_shortcuts_map_to_keys() -> None:
    settings = load_settings(DEFAULT_CONFIG, {"DATA_DIR": "/judge/data", "PORT": "9000"})
    assert settings.data.dir == Path("/judge/data")
    assert settings.runtime.port == 9000


def test_env_values_parse_as_yaml_scalars() -> None:
    assert env_overrides({"YUBI__a__b": "0.05", "YUBI__a__c": "[0, 5]"}) == {
        "a": {"b": 0.05, "c": [0, 5]}
    }


def test_malformed_env_override_raises() -> None:
    with pytest.raises(ConfigError):
        env_overrides({"YUBI__logging__": "x"})


def test_deep_merge_keeps_untouched_branches() -> None:
    assert deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"c": 3}}) == {"a": {"b": 1, "c": 3}}


def test_hash_is_stable_and_sensitive() -> None:
    first = load_settings(DEFAULT_CONFIG, {})
    second = Settings.model_validate(first.model_dump())
    assert config_hash(first) == config_hash(second)
    assert len(config_hash(first)) == 12
    assert config_hash(first) != config_hash(load_settings(DEFAULT_CONFIG, {"YUBI__seed": "1"}))


def _leaf_fields(model: type[Section], prefix: str = "") -> list[tuple[str, object]]:
    leaves: list[tuple[str, object]] = []
    for name, field in model.model_fields.items():
        annotation = field.annotation
        if isinstance(annotation, type) and issubclass(annotation, Section):
            leaves.extend(_leaf_fields(annotation, f"{prefix}{name}."))
        else:
            leaves.append((f"{prefix}{name}", field.json_schema_extra))
    return leaves


def test_every_leaf_declares_a_reload_class() -> None:
    for key, extra in _leaf_fields(Settings):
        assert isinstance(extra, dict), key
        assert extra.get("reload") in {"hot", "warm", "cold"}, key


def test_dumped_paths_use_forward_slashes() -> None:
    nested = Path("data") / "sample" / "judge"
    settings = load_settings(DEFAULT_CONFIG, {"DATA_DIR": str(nested)})
    assert settings.model_dump(mode="json")["data"]["dir"] == "data/sample/judge"


def test_data_dir_shortcut_is_a_plain_string() -> None:
    assert load_settings(DEFAULT_CONFIG, {"DATA_DIR": "yes"}).data.dir == Path("yes")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"YUBI__solver__lo": "-1.0"}, "solver.lo"),
        ({"YUBI__pricing__compounding_per_year": "2", "YUBI__solver__lo": "-2.0"}, "solver.lo"),
        ({"YUBI__solver__lo": "1.5"}, "solver.lo"),
    ],
)
def test_solver_bracket_validators(overrides: dict[str, str], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load_settings(DEFAULT_CONFIG, overrides)


def test_env_override_names_are_case_insensitive_for_windows_environments() -> None:
    from valuation.config import env_overrides

    assert env_overrides({"YUBI__RUNTIME__WEB_DIR": "x"}) == {"runtime": {"web_dir": "x"}}
