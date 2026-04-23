"""
LLM factory — single place to instantiate an LLM for any provider.

Usage:
    from app.services.llm_factory import get_llm, get_router_llm

    llm = get_llm()           # full model, for agent_node
    router_llm = get_router_llm()  # cheap fast model, for skill_router
"""
from typing import Union

from langchain_core.language_models import BaseChatModel

from app.config import settings


def get_llm(max_tokens: int = 2048) -> BaseChatModel:
    """Return the primary LLM configured by LLM_PROVIDER / LLM_MODEL."""
    return _build_llm(model=settings.llm_model, max_tokens=max_tokens)


def get_router_llm(max_tokens: int = 256) -> BaseChatModel:
    """Return a small/cheap LLM for intent routing."""
    return _build_llm(model=settings.effective_router_model, max_tokens=max_tokens)


def _build_llm(model: str, max_tokens: int) -> BaseChatModel:
    provider = settings.llm_provider.lower()

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic  # noqa: PLC0415

        return ChatAnthropic(  # type: ignore[call-arg]
            model=model,
            max_tokens=max_tokens,
            anthropic_api_key=settings.anthropic_api_key,  # type: ignore[arg-type]
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI  # noqa: PLC0415

        return ChatOpenAI(  # type: ignore[call-arg]
            model=model,
            max_tokens=max_tokens,
            openai_api_key=settings.openai_api_key,  # type: ignore[arg-type]
        )

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI  # noqa: PLC0415

        return ChatGoogleGenerativeAI(  # type: ignore[call-arg]
            model=model,
            max_output_tokens=max_tokens,
            google_api_key=settings.google_api_key,  # type: ignore[arg-type]
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER: '{provider}'. "
        f"Must be one of: anthropic | openai | gemini"
    )
