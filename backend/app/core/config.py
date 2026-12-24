"""All settings come from the environment (or .env). No secrets live in code."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/bi"
    jwt_secret: str  # required: the app refuses to start without it
    token_minutes: int = 60
    allow_org_signup: bool = True
    cors_origins: str = "http://localhost:5173"
    storage_dir: Path = ROOT / "storage"
    prompts_dir: Path = ROOT / "prompts"
    max_upload_mb: int = 50
    max_rows: int = 500_000

    llm_base_url: str = "http://localhost:11434/v1"  # Ollama's OpenAI-compatible API
    llm_model: str = "qwen3.5:4b"
    llm_api_key: str = ""
    llm_temperature: float = 0.2
    llm_max_tokens: int = 2000
    llm_timeout: float = 180
    llm_retries: int = 2
    llm_reasoning_effort: str = ""  # "none" turns off thinking on Ollama reasoning models
    llm_cost_per_1k_input: float = 0.0
    llm_cost_per_1k_output: float = 0.0

    search_provider: str = ""  # "", "tavily" or "searxng"
    search_url: str = ""
    search_api_key: str = ""
    search_allowed_domains: str = ""  # comma separated; empty = any public domain

    max_task_retries: int = 2
    max_graph_steps: int = 25
    max_llm_calls: int = 40
    max_workflow_tokens: int = 200_000
    workflow_timeout_s: int = 1800
    login_attempts_per_minute: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
