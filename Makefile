# Run everything: make check
RUN := uv run --locked

.PHONY: setup check format lint test fix

setup: ## Install the exact locked packages
	uv sync --locked

check: ## Every check, side by side. All of them run, even if one fails
	@uv sync --locked --quiet
	@$(MAKE) --no-print-directory -k -j3 format lint test
	@echo "make check: all passed"

format:
	$(RUN) ruff format --check .

lint:
	$(RUN) ruff check .

test:
	$(if $(wildcard tests),$(RUN) pytest -q,@echo "no tests yet")

fix: ## Apply safe formatting and lint fixes
	$(RUN) ruff format .
	$(RUN) ruff check --fix .
