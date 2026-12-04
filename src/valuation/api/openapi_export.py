"""Write the OpenAPI document generated from api/schemas.py and api/routes.py (`make openapi`)."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from valuation.api.routes import api

CONTRACT_PATH = Path("contracts/openapi.yaml")


def render() -> str:
    return yaml.safe_dump(api.openapi(), sort_keys=True, allow_unicode=True, width=100)


def main() -> int:
    CONTRACT_PATH.write_text(render(), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
