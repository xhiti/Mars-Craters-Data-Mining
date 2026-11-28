.DEFAULT_GOAL := help
.PHONY: help install lint format test profile run reference check-reference clean

help: ## Show this help
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

install: ## Install the package with development tools into the active environment
	python -m pip install -e ".[dev]"

lint: ## Check code style and common mistakes
	ruff check .
	ruff format --check .

format: ## Apply the code style
	ruff check --fix .
	ruff format .

test: ## Run the test suite with coverage
	python -m pytest --cov

profile: ## Validate the catalogue and show how the sample is selected
	mars-crater-analysis profile

run: ## Run every analysis and write the results to reports/
	mars-crater-analysis run --output reports --excel

reference: ## Regenerate the committed reference results in docs/reference/
	mars-crater-analysis run --output docs/reference

check-reference: ## Check that docs/reference/ matches a fresh run
	mars-crater-analysis run --output reports --no-figures
	python scripts/compare_tables.py reports/tables docs/reference/tables

clean: ## Remove caches and run outputs
	rm -rf reports .pytest_cache .ruff_cache .coverage htmlcov build dist
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
