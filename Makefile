.PHONY: format lint check dev migrate test coverage

format:
	uv run ruff format .
	uv run black .

lint:
	uv run ruff check --fix .

check:
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy app

dev:
	docker compose up --build

migrate:
	uv run alembic upgrade head

test:
	docker compose exec backend uv run pytest tests/ -v -n auto

coverage:
	docker compose exec backend uv run pytest tests/ --cov --cov-report=term-missing --cov-report=html -n auto
