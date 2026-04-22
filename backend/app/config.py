from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-4-20250514"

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


settings = Settings()
