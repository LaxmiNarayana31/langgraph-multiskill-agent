from pydantic_settings import BaseSettings, SettingsConfigDict

_ROUTER_MODEL_DEFAULTS: dict[str, str] = {
    "anthropic": "claude-haiku-4-5-20251001",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-2.0-flash",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM — provider + keys
    llm_provider: str = "anthropic"  # anthropic | openai | gemini
    llm_model: str = "claude-sonnet-4-20250514"
    router_model: str = ""  # blank → auto-selected per provider (see below)

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://eerly:changeme@localhost:5432/eerly_agent"
    sync_database_url: str = "postgresql://eerly:changeme@localhost:5432/eerly_agent"

    # External
    tavily_api_key: str = ""
    languagetool_url: str = "https://api.languagetool.org/v2/check"

    # App
    backend_url: str = "http://localhost:8000"
    secret_key: str = "change_this"
    history_compression_threshold: int = 4000
    max_history_turns: int = 20
    context_window_budget: int = 16000
    response_reservation: int = 2000

    @property
    def effective_router_model(self) -> str:
        """Return the router model, auto-selecting a cheap default per provider."""
        if self.router_model:
            return self.router_model
        return _ROUTER_MODEL_DEFAULTS.get(self.llm_provider, self.llm_model)


settings = Settings()
