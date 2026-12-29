.PHONY: install data load dbt test all clean
DUCKDB_PATH ?= $(CURDIR)/data/warehouse.duckdb
export DUCKDB_PATH

install:
	pip install -e ".[dev]"
data:
	python -m ingestion.generate_data --out data/raw
load:
	python -m ingestion.load_raw --raw-dir data/raw
dbt:
	cd dbt_project && dbt build --profiles-dir .
test:
	ruff check . && pytest -q
all: data load dbt test
clean:
	rm -rf data/raw data/*.duckdb dbt_project/target dbt_project/logs
