.PHONY: install test run docker

install:
	uv sync

test:
	uv run pytest -q

run:
	uv run python -m gitscout.main

docker:
	docker compose up -d
