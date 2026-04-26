"""
Central configuration via pydantic-settings.
All secrets and tunables from environment variables / .env file.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Find .env: check current dir first, then parent (project root)
_env_file = Path(".env")
if not _env_file.exists():
    _env_file = Path(__file__).resolve().parents[3] / ".env"  # backend/app/config -> root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_env_file), extra="ignore")

    # ==== LLM ====
    llm_provider: str = "groq"
    llm_model: str = "llama-3.3-70b-versatile"
    router_model: str = "llama-3.1-8b-instant"
    groq_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""

    # ==== Database (REQUIRED — app won't start without these) ====
    db_user: str
    db_password: str
    db_host: str
    db_port: int = 5432
    db_name: str

    # ==== External tools ====
    tavily_api_key: str = ""

    # ==== Overridable via env ====
    backend_url: str = "http://localhost:8000"

    # ==== Application constants (not env vars, internal tuning knobs) ====
    LANGUAGETOOL_URL: str = "https://api.languagetool.org/v2/check"
    HISTORY_COMPRESSION_THRESHOLD: int = 4000
    MAX_HISTORY_TURNS: int = 20
    CONTEXT_WINDOW_BUDGET: int = 16000
    RESPONSE_RESERVATION: int = 2000

    @property
    def async_database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def sync_database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()
