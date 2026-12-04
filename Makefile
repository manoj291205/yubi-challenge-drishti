.PHONY: run local pipeline benchmarks test lint time-run openapi sample validate-data

IMAGE ?= yubi-p2

run:
	docker build -t $(IMAGE) .
	docker run --rm -p 8000:8000 $(IMAGE)

local:
	uv sync --locked
	uv run python -m valuation.pipeline

pipeline:
	uv run python -m valuation.pipeline --no-serve

benchmarks:
	uv run python -m valuation.pipeline --no-serve --docs

test:
	uv run pytest -q --hypothesis-profile=ci --cov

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
