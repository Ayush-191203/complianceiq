.PHONY: install api web test lint eval eval-retrieval demo export mcp up

install:          ## backend + frontend deps
	cd backend && uv sync
	cd frontend && npm ci

api:              ## API on :8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

web:              ## UI on :5173
	cd frontend && npm run dev

test:             ## offline tests (no keys)
	cd backend && uv run pytest -q
	cd frontend && npm run check

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

eval:             ## full eval: retrieval ablation + agent on the gold set (needs GEMINI_API_KEY)
	cd backend && uv run python -m eval.run_eval

eval-retrieval:   ## retrieval ablation + extraction coverage only (embeddings, no LLM calls)
	cd backend && uv run python -m eval.run_eval --skip-agent

demo:             ## re-record the demo analysis (full corpus, ~200 LLM calls)
	cd backend && uv run python -m scripts.record_demo

export:           ## write the frontend's static demo files from the recorded run + eval
	cd backend && uv run python -m scripts.export_frontend

mcp:              ## run the MCP server on stdio (for Claude Desktop)
	cd backend && uv run python -m app.mcp_server

up:
	docker compose up --build
