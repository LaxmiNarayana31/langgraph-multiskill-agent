import sqlalchemy

from fastapi import APIRouter

from app.config import engine
from app.config.settings import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    checks: dict[str, str] = {}

    # DB check
    try:
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        checks["database"] = "connected"
    except Exception as e:
        checks["database"] = f"error: {e}"

    # LLM API check — show which provider is active and whether a key is set
    provider = settings.llm_provider.lower()
    if provider == "openai":
        checks["llm_api"] = "configured" if settings.openai_api_key else "no OPENAI_API_KEY set"
    elif provider == "gemini":
        checks["llm_api"] = "configured" if settings.google_api_key else "no GOOGLE_API_KEY set"
    elif provider == "groq":
        checks["llm_api"] = "configured" if settings.groq_api_key else "no GROQ_API_KEY set"
    else:
        checks["llm_api"] = f"unknown provider: {provider}"

    checks["llm_provider"] = provider
    checks["llm_model"] = settings.llm_model
    checks["router_model"] = settings.router_model

    # Tavily check
    checks["tavily_api"] = "configured" if settings.tavily_api_key else "not configured"

    all_ok = checks.get("database") == "connected" and checks.get("llm_api") == "configured"
    return {
        "status": "healthy" if all_ok else "degraded",
        "database": checks["database"],
        "llm_provider": checks["llm_provider"],
        "llm_model": checks["llm_model"],
        "tavily_api": checks["tavily_api"],
    }
