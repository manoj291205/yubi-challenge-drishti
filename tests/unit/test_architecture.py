from __future__ import annotations

import ast
from pathlib import Path

SRC = Path("src/valuation")

CORE = {
    "calendar", "daycount", "schedule", "pricing", "solver", "curve", "features",
    "baselines", "model", "conformal", "engine", "stats", "portfolio",
}  # fmt: skip
DATA = {"market", "store"}
ORCH = {"backtest", "crisis", "pipeline", "state", "agents", "log", "datatools"}
API = {"api"}
LAYER_OF = {
    **dict.fromkeys(CORE, 1),
    **dict.fromkeys(DATA, 2),
    **dict.fromkeys(ORCH, 3),
    **dict.fromkeys(API, 4),
    "config": 0,
}
CORE_FORBIDDEN = {"fastapi", "duckdb", "uvicorn", "logging", "time", "os", "pathlib", "random"}


def _top(module_path: Path) -> str:
    return module_path.relative_to(SRC).parts[0].removesuffix(".py")


def _imports(path: Path) -> tuple[set[str], set[str]]:
    """Return (valuation top-level modules imported, other import roots)."""
    internal: set[str] = set()
    external: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: use absolute imports"
            assert node.module
            names = [node.module]
            if node.module == "valuation":
                names += [f"valuation.{alias.name}" for alias in node.names]
        for name in names:
            parts = name.split(".")
            if parts[0] == "valuation":
                if len(parts) > 1:
                    internal.add(parts[1])
            else:
                external.add(parts[0])
    return internal, external


def _modules() -> list[Path]:
    return [p for p in SRC.rglob("*.py") if p.name != "__init__.py"]


def test_every_module_belongs_to_a_layer() -> None:
    unknown = {_top(p) for p in _modules()} - set(LAYER_OF)
    assert not unknown, f"assign a layer in test_architecture.py: {sorted(unknown)}"


def test_dependencies_point_downward() -> None:
    for path in _modules():
        importer = _top(path)
        internal, _ = _imports(path)
        for imported in internal - {importer}:
            assert LAYER_OF[imported] <= LAYER_OF[importer], f"{importer} imports {imported}"


def test_core_modules_stay_pure() -> None:
    for path in _modules():
        if _top(path) in CORE:
            _, external = _imports(path)
            banned = external & CORE_FORBIDDEN
            assert not banned, f"{path} imports {sorted(banned)}"


def test_nothing_imports_api() -> None:
    for path in _modules():
        if _top(path) != "api":
            internal, _ = _imports(path)
            assert "api" not in internal, f"{path} imports api"


def test_api_never_imports_the_generator() -> None:
    for path in (SRC / "api").rglob("*.py"):
        assert "market.generator" not in path.read_text(encoding="utf-8")
