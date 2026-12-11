PY ?= .venv/bin/python
PIP ?= .venv/bin/pip

.PHONY: setup data test lint format run report notebook clean

setup:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev,data,notebook]"

data:
	$(PY) scripts/fetch_data.py

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format:
	$(PY) -m ruff format .
	$(PY) -m ruff check --fix .

test:
	$(PY) -m pytest

run:
	$(PY) -m rentas.pipeline

report:
	$(PY) -m rentas.report

clean:
	rm -rf data/processed/*.duckdb reports/figures/*.png .pytest_cache .ruff_cache

notebook:
	$(PY) scripts/build_notebook.py
