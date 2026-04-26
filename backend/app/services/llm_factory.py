"""
LLM factory — single place to instantiate an LLM for any provider.
Uses centralised pydantic-settings config, never raw os.getenv().
"""

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from app.config.settings import settings


def get_llm(max_tokens: int = 2048) -> BaseChatModel:
    """Return the primary LLM configured by LLM_PROVIDER / LLM_MODEL."""
    return _build_llm(model=settings.llm_model, max_tokens=max_tokens)


def get_router_llm(max_tokens: int = 256) -> BaseChatModel:
    """Return a small/cheap LLM for intent routing."""
    return _build_llm(model=settings.router_model, max_tokens=max_tokens)


def _build_llm(model: str, max_tokens: int) -> BaseChatModel:
    provider = settings.llm_provider.lower()

    if provider == "openai":
        return ChatOpenAI(
            model=model,
            max_tokens=max_tokens,
            openai_api_key=settings.openai_api_key,
        )

    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=model,
            max_output_tokens=max_tokens,
            google_api_key=settings.google_api_key,
        )

    if provider == "groq":
        return ChatGroq(
            model=model,
            max_tokens=max_tokens,
            groq_api_key=settings.groq_api_key,
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER: '{provider}'. "
        f"Must be one of: openai | gemini | groq"
    )
