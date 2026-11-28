.DEFAULT_GOAL := help
.PHONY: help check lint format typecheck test benchmark build docs notebooks init data demo docker down

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  make %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

check: lint typecheck test benchmark ## Everything CI checks: lint, types, tests, benchmarks

lint: ## Ruff: rules and formatting, without changing files
	uv run ruff check
	uv run ruff format --check

format: ## Format the code and fix what ruff can fix
	uv run ruff format
	uv run ruff check --fix

typecheck: ## mypy, strict
	uv run mypy

test: ## The tests, with coverage (no network)
	uv run pytest --cov --cov-report=term-missing

benchmark: ## The 41 known floods and the faithfulness set (no network)
	uv run python -m benchmarks.floods --check
	uv run python -m benchmarks.faithful score --check

build: ## Build the wheel and the sdist into dist/
	uv build

docs: ## Build the documentation site, llms.txt and llms-full.txt into site/
	uv run --group docs zensical build --clean --strict
	uv run --group docs python tools/build_llms.py

notebooks: ## Run every notebook again and save the results (needs the network and `make data`)
	cd notebooks && uv run --group examples jupyter nbconvert --to notebook --execute --inplace *.ipynb

init: ## Install everything and download the data of the demo (needs uv)
	sh scripts/init.sh

data: ## Download the history and the newest forecast of the places, into ./data
	sh scripts/fetch-data.sh

demo: ## The demo, on http://localhost:3008 (needs uv and Node)
	sh scripts/demo.sh

docker: ## The same with Docker alone: build the images, run the demo
	docker compose up --build

down: ## Stop the demo and remove its containers (the data downloaded stay)
	docker compose --profile tools --profile mcp --profile notebooks down --remove-orphans
