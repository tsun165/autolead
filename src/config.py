from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "AutoLead"
    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_host: str = "0.0.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: str = "http://localhost:3000"

    # LLM — "fpt": FPT AI Factory (OpenAI-compatible endpoint), used for testing.
    # To switch to OpenAI's own GPT-4o: LLM_PROVIDER=openai, OPENAI_API_KEY, MODEL_NAME=gpt-4o.
    llm_provider: Literal["fpt", "openai"] = "fpt"
    fpt_base_url: str = "https://mkp-api.fptcloud.com/v1"
    fpt_api_key: str = ""
    # Optional per-model keys (ADR-046): {"DeepSeek-V4-Flash": "<key>"}; a model not listed uses FPT_API_KEY.
    # Since 15/10 one FPT key covers every model, so this stays empty.
    fpt_model_keys: dict[str, str] = {}
    fpt_model: str = "gpt-oss-120b"
    openai_api_key: str = ""
    model_name: str = "gpt-4o"
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    # LLM gateway (ADR-033): per-role provider chain "provider:model,provider:model", tried in order.
    # Empty agent/json chain = the single provider above; empty judge chain = no judge (eval only).
    llm_agent_chain: str = ""
    llm_json_chain: str = ""
    llm_judge_chain: str = ""
    # The agent writes one lead sentence on top of the blocks (ADR-053); off = prompt and reply exactly as before.
    # Off by default: the 16/10 eval did not meet the bar (tham-chieu/cau-dan-2026-10-16.md).
    chat_lead_sentence: bool = False
    llm_timeout_s: float = Field(default=30, gt=0)
    # Excel import (ADR-045): a background batch, so its own chain, a longer timeout and room for a
    # reasoning model's thinking (gpt-oss spent all 2,000 tokens thinking, 09/10). Empty chain = the json chain.
    llm_import_chain: str = ""
    llm_import_timeout_s: float = Field(default=120, gt=0)
    llm_import_max_tokens: int = Field(default=8000, gt=0)
    # Thinking off for import rows (chat_template_kwargs, FPT): DeepSeek-V4-Flash 30 s → 0.7 s per row with the
    # same facts (09/10). Models that do not know the option ignore it (gpt-oss-120b).
    llm_import_thinking: bool = False

    # Chat screenshot reading (ADR-043, ADR-049): an OpenAI-compatible VLM. Default = llama-server running Vintern on
    # this machine (the team's chat OCR MVP), so the image never leaves it. A VLM on another host needs VLM_ALLOW_REMOTE (ADR-017).
    vlm_base_url: str = "http://127.0.0.1:8091/v1"
    vlm_model: str = "vintern"
    vlm_api_key: str = ""
    vlm_allow_remote: bool = False
    vlm_timeout_s: float = Field(default=60, gt=0)
    vlm_workers: int = Field(default=4, ge=1, le=16)  # bubbles read in parallel (= llama-server slots, -np)
    vlm_max_bytes: int = 8_000_000

    # Cost locks, counted on the server per account (ADR-039)
    chat_per_minute: int = 10
    chat_per_day: int = 100
    chat_per_session: int = 200
    chat_max_chars: int = 2000

    # Tracing (ADR-033): Langfuse is on when both keys are set; only PII-masked text is sent.
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = Field(
        default="https://cloud.langfuse.com", validation_alias=AliasChoices("langfuse_base_url", "langfuse_host")
    )

    # Database
    database_url: str = "postgresql+psycopg://p102:p102dev@localhost:5433/p102"
    # Deploy DB (ADR-029), used only by `python -m src.db.push_remote`. Supabase session pooler URL.
    supabase_database_url: str = ""

    # Login gate on /api (ADR-031). Empty URL = no login (local dev, tests). Both values are public.
    supabase_url: str = ""
    supabase_publishable_key: str = ""

    @field_validator("database_url", "supabase_database_url")
    @classmethod
    def _psycopg_driver(cls, url: str) -> str:
        # Supabase / Render hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    # Scoring: active barem version in config/scoring/ (US-10: change it, then run src.db.rescore)
    barem_version: str = "v0"

    # Vector Store
    chroma_persist_dir: str = "./data/chroma"


@lru_cache
def get_settings() -> Settings:
    return Settings()
