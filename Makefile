.PHONY: help install dev backend frontend build test test-mysqlpg seed clean

PY ?= uv run python
help:
	@echo "LiteQuery make targets (uv-managed Python at backend/.venv):"
	@echo "  make install   - uv sync (backend deps) + yarn install (frontend)"
	@echo "  make dev       - run backend (:8000) and frontend dev (:5173) together"
	@echo "  make backend   - run backend only (uvicorn; serves built frontend if present)"
	@echo "  make frontend  - run frontend dev server only (proxies /api -> 8000)"
	@echo "  make build     - build frontend for production (frontend/dist)"
	@echo "  make test      - run backend pytest suite (SQLite live)"
	@echo "  make test-mysqlpg - same but also run MySQL+PG live tests (set DSNs)"
	@echo "  make seed      - (re)seed the demo datasource"
	@echo "  make clean     - remove build artefacts"

install:
	cd backend && uv sync
	cd frontend && (yarn install || npm install)

backend:
	cd backend && uv run litequery

frontend:
	cd frontend && yarn dev

build:
	cd frontend && yarn build

dev:
	@echo "backend -> :8000 | frontend -> :5173"
	@cd backend && uv run litequery & echo $$! > .backend.pid
	@cd frontend && yarn dev

test:
	cd backend && uv run pytest

# cross-DB live tests. Edit the DSNs to match your local MySQL/PG, or export them in your shell.
test-mysqlpg:
	cd backend && \
	  LITEQUERY_TEST_MYSQL_DSN='root:12345@127.0.0.1:3306/chat2db_test' \
	  LITEQUERY_TEST_PG_DSN='postgres:postgres123@127.0.0.1:5432/db-chat' \
	  uv run pytest

seed:
	cd backend && uv run python -m litequery.seed.demo

clean:
	rm -rf frontend/dist .pytest_cache backend/**/__pycache__ backend/.pytest_cache
	find backend -type d -name __pycache__ -prune -exec rm -rf {} +
