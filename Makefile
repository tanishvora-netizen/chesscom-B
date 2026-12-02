.PHONY: setup test demo eval live

setup:
	uv sync

test:
	uv run pytest -q

demo eval live:
	@echo "make $@: not built yet"; exit 1
