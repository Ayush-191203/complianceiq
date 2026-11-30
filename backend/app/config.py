"""Runtime configuration — env-driven so providers, budgets and stores change without code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO / ".env", BACKEND / ".env"), extra="ignore", populate_by_name=True)

    # --- LLM (OpenAI-compatible; Gemini by default) ---
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    llm_api_key: str = Field(default="", validation_alias=AliasChoices("LLM_API_KEY", "GEMINI_API_KEY"))
    llm_model: str = "gemini-3.5-flash-lite"
    llm_fast_model: str = ""
    llm_fallback_base_url: str = ""
    llm_fallback_api_key: str = ""
    llm_fallback_model: str = "gemini-3.1-flash-lite"
    # USD / 1M tokens (Gemini 3.5 Flash-Lite list price; free tier = $0)
    llm_price_in: float = 0.30
    llm_price_out: float = 2.50
    llm_timeout_s: float = 90.0

    # --- Embeddings ---
    embed_model: str = "gemini-embedding-001"
    embed_dims: int = 768

    # --- Retrieval ---
    qdrant_url: str = ""  # optional Qdrant Cloud; default is in-process local mode
    qdrant_api_key: str = ""
    # default chosen by the retrieval ablation (eval/): hybrid RRF beat cross-encoder rerank + MMR on
    # regulation→policy matching; the LLM grading step of the agent provides precision instead
    retrieval_mode: str = "hybrid"
    retrieve_k: int = 20  # candidates per retriever before fusion
    rerank_k: int = 12  # fused candidates sent to the cross-encoder (when enabled)
    final_k: int = 6  # candidates handed to the agent
    rrf_k: int = 60
    mmr_lambda: float = 0.75
    reranker_model: str = "ms-marco-TinyBERT-L-2-v2"

    # --- Agent budgets ---
    max_rewrites: int = 2
    max_obligations: int = 60
    max_upload_bytes: int = 3_000_000
    analysis_concurrency: int = 4

    # --- Abuse / cost ---
    analyses_per_ip_per_hour: int = 3
    analyses_per_day_global: int = 20

    data_dir: Path = REPO / "data"
    runtime_dir: Path = BACKEND / "data" / "runtime"
    cors_origins: str = "*"
    log_level: str = "INFO"

    @property
    def fast_model(self) -> str:
        return self.llm_fast_model or self.llm_model


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.runtime_dir.mkdir(parents=True, exist_ok=True)
    return s
