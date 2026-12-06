.PHONY: run local pipeline benchmarks test lint web stress bench adversary time-run openapi sample validate-data

IMAGE ?= yubi-p2

# The run recipe uses make functions, not shell syntax, so it works the same from sh (Linux,
# macOS, Git Bash) and from Windows cmd or PowerShell. A relative DATA_DIR is taken from this
# folder, and the quotes keep a path with spaces whole. MSYS_NO_PATHCONV stops Git Bash
# rewriting /app/judge-data into a Windows path.
HOST_PORT ?= 8000
DATA_HEAD = $(firstword $(subst \,/,$(DATA_DIR)))
DATA_PATH = $(if $(or $(filter /%,$(DATA_HEAD)),$(findstring :/,$(DATA_HEAD))),$(DATA_DIR),$(CURDIR)/$(DATA_DIR))

run: export MSYS_NO_PATHCONV = 1
run:
	docker build -t $(IMAGE) .
	docker run --rm -p $(HOST_PORT):8000 $(if $(DATA_DIR),-v "$(DATA_PATH):/app/judge-data:ro" -e DATA_DIR=judge-data) $(foreach v,$(filter YUBI__%,$(.VARIABLES)),-e $(v)=$($(v))) $(IMAGE)

web:
	cd src/web && npm ci --no-audit --no-fund && npm run build

local: web
	uv sync --locked
	uv run python -m valuation.pipeline

pipeline:
	uv run python -m valuation.pipeline --no-serve

benchmarks:
	uv run python -m valuation.pipeline --no-serve --docs

test: $(if $(wildcard src/web/dist/index.html),,web)
	uv run pytest -q --hypothesis-profile=ci --cov

stress:
	uv run pytest -q -m stress tests/integration/test_stress.py

bench:
	uv run pytest -q -m bench tests/benchmarks

adversary:
	uv run python -m valuation.agents.adversary $(URL)

lint:
	uv run ruff check src tests
	uv run mypy

time-run:
	@start=$$(date +%s); \
	docker build -t $(IMAGE) . && \
	docker run --rm -e YUBI__runtime__serve=false $(IMAGE) && \
	echo "time-run seconds: $$(( $$(date +%s) - start ))"

openapi:
	uv run python -m valuation.api.openapi_export

sample:
	uv run python -m valuation.datatools sample

validate-data:
	uv run python -m valuation.datatools validate
