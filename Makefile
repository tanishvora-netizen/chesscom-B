.PHONY: setup test demo eval live

setup:
	uv sync

test:
	uv run pytest -q

demo:
	uv run python -m leakfinder.app replay

eval:
	uv run python -m leakfinder.evaluate $(N)

live:
	uv run python -m leakfinder.app live
