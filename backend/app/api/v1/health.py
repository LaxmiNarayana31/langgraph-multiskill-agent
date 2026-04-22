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

    # LLM API check
    try:
        if settings.llm_provider == "anthropic" and settings.anthropic_api_key:
            checks["llm_api"] = "configured"
        elif settings.openai_api_key:
            checks["llm_api"] = "configured"
        else:
            checks["llm_api"] = "no key configured"
    except Exception as e:
        checks["llm_api"] = f"error: {e}"

    # Tavily check
    checks["tavily"] = "configured" if settings.tavily_api_key else "not configured"

    all_ok = all(v in ("ok", "configured") for v in checks.values())
    return {"status": "healthy" if all_ok else "degraded", "checks": checks}
