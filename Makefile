# Convenience targets. Run `make help` to see them.

.PHONY: help install install-dev run info export test lint clean server

help:
	@echo "SeaScope make targets:"
	@echo "  make install       install runtime dependencies and the package"
	@echo "  make install-dev   also install test tooling"
	@echo "  make run           run the pipeline on the configured source"
	@echo "  make info          print a summary of stored sightings"
	@echo "  make export        write GeoJSON, CSV, and an HTML map"
	@echo "  make server        run the mock sync server for testing"
	@echo "  make test          run the unit tests"
	@echo "  make clean         remove caches and build artifacts"

install:
	pip install -r requirements.txt
	pip install -e .

install-dev:
	pip install -e ".[dev]"

run:
	seascope run

info:
	seascope info

export:
	seascope export geojson
	seascope export csv
	seascope export html

server:
	python scripts/mock_server.py

test:
	pytest

clean:
	rm -rf build dist *.egg-info src/*.egg-info .pytest_cache .coverage htmlcov
	find . -type d -name __pycache__ -not -path "./demo_env/*" -exec rm -rf {} + 2>/dev/null || true
