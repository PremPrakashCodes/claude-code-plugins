.PHONY: test lint format format-check check clean

# Every plugin with a pyproject.toml. Narrow to one with `make test PLUGINS=plugins/status-line`.
PLUGINS ?= $(patsubst %/pyproject.toml,%,$(wildcard plugins/*/pyproject.toml))
PYTHON ?= python3
# The repository-wide checks in tests/.
SHARED = tests

test:
	@set -e; for dir in $(PLUGINS); do \
		echo "==> $$dir: tests"; \
		(cd $$dir && $(PYTHON) -m unittest discover -s tests); \
	done
	@echo "==> repository: tests"; $(PYTHON) -m unittest discover -s $(SHARED)

lint:
	@set -e; for dir in $(PLUGINS); do \
		echo "==> $$dir: ruff check"; \
		(cd $$dir && ruff check .); \
	done
	@echo "==> repository: ruff check"; ruff check $(SHARED)

format:
	@set -e; for dir in $(PLUGINS); do \
		echo "==> $$dir: ruff format"; \
		(cd $$dir && ruff format .); \
	done
	@echo "==> repository: ruff format"; ruff format $(SHARED)

format-check:
	@set -e; for dir in $(PLUGINS); do \
		echo "==> $$dir: ruff format --check"; \
		(cd $$dir && ruff format --check .); \
	done
	@echo "==> repository: ruff format --check"; ruff format --check $(SHARED)

check: test lint format-check

clean:
	find . -type d \( -name __pycache__ -o -name .ruff_cache -o -name .mypy_cache -o -name .pytest_cache \) -prune -exec rm -rf {} +
