.PHONY: install test run docker demo-reset

install:
	uv sync

test:
	uv run pytest -q

run:
	uv run python -m gitscout.main

docker:
	docker compose up -d

demo-reset:
	uv run python scripts/demo_reset.py --minutes 3
