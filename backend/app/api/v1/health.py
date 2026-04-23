import sqlalchemy
from fastapi import APIRouter

from app.config import settings
from app.database import engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    checks: dict[str, str] = {}

    # DB check
    try:
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {e}"

    # LLM API check — show which provider is active and whether a key is set
    provider = settings.llm_provider.lower()
    try:
        if provider == "anthropic":
            checks["llm_api"] = "configured" if settings.anthropic_api_key else "no ANTHROPIC_API_KEY set"
        elif provider == "openai":
            checks["llm_api"] = "configured" if settings.openai_api_key else "no OPENAI_API_KEY set"
        elif provider == "gemini":
            checks["llm_api"] = "configured" if settings.google_api_key else "no GOOGLE_API_KEY set"
        else:
            checks["llm_api"] = f"unknown provider: {provider}"
    except Exception as e:
        checks["llm_api"] = f"error: {e}"

    checks["llm_provider"] = provider
    checks["llm_model"] = settings.llm_model
    checks["router_model"] = settings.effective_router_model

    # Tavily check
    checks["tavily"] = "configured" if settings.tavily_api_key else "not configured (Research Analyst disabled)"

    all_ok = all(
        v in ("ok", "configured")
        for k, v in checks.items()
        if k not in ("llm_provider", "llm_model", "router_model", "tavily")
    )
    return {"status": "healthy" if all_ok else "degraded", "checks": checks}
