"""
test_llm_providers.py -- Tests each configured LLM provider independently.
Run with: uv run test_llm_providers.py
"""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
env_file = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_file)

TEST_PROMPT = "Say HELLO in exactly 3 words."
RESULTS: dict[str, str] = {}


async def test_groq():
    provider = "groq"
    key = os.getenv("GROQ_API_KEY", "")
    model = "llama-3.3-70b-versatile"
    if not key:
        RESULTS[provider] = "SKIPPED -- no GROQ_API_KEY set"
        return
    try:
        from langchain_groq import ChatGroq
        from langchain_core.messages import HumanMessage
        llm = ChatGroq(model=model, max_tokens=64, groq_api_key=key)
        resp = await llm.ainvoke([HumanMessage(content=TEST_PROMPT)])
        RESULTS[provider] = f"OK -- model={model} | response: {str(resp.content)[:80]}"
    except Exception as e:
        RESULTS[provider] = f"FAILED -- {e}"


async def test_gemini():
    provider = "gemini"
    key = os.getenv("GOOGLE_API_KEY", "")
    model = "gemini-2.0-flash"
    if not key:
        RESULTS[provider] = "SKIPPED -- no GOOGLE_API_KEY set"
        return
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import HumanMessage
        llm = ChatGoogleGenerativeAI(model=model, max_output_tokens=64, google_api_key=key)
        resp = await llm.ainvoke([HumanMessage(content=TEST_PROMPT)])
        RESULTS[provider] = f"OK -- model={model} | response: {str(resp.content)[:80]}"
    except Exception as e:
        RESULTS[provider] = f"FAILED -- {e}"


async def test_openai():
    provider = "openai"
    key = os.getenv("OPENAI_API_KEY", "")
    model = "gpt-4o-mini"
    if not key:
        RESULTS[provider] = "SKIPPED -- no OPENAI_API_KEY set"
        return
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        llm = ChatOpenAI(model=model, max_tokens=64, openai_api_key=key)
        resp = await llm.ainvoke([HumanMessage(content=TEST_PROMPT)])
        RESULTS[provider] = f"OK -- model={model} | response: {str(resp.content)[:80]}"
    except Exception as e:
        RESULTS[provider] = f"FAILED -- {e}"


async def test_tavily():
    provider = "tavily"
    key = os.getenv("TAVILY_API_KEY", "")
    if not key:
        RESULTS[provider] = "SKIPPED -- no TAVILY_API_KEY set"
        return
    try:
        from langchain_community.tools.tavily_search import TavilySearchResults
        tool = TavilySearchResults(max_results=1, tavily_api_key=key)
        result = await tool.ainvoke({"query": "LangGraph 2024"})
        RESULTS[provider] = f"OK -- result preview: {str(result)[:100]}"
    except Exception as e:
        RESULTS[provider] = f"FAILED -- {e}"


async def main():
    print("\n" + "="*60)
    print("  LLM PROVIDER TEST SUITE")
    print("="*60)

    await asyncio.gather(
        test_groq(),
        test_gemini(),
        test_openai(),
        test_tavily(),
    )

    print()
    for provider, result in RESULTS.items():
        if result.startswith("OK"):
            status = "[PASS]"
        elif result.startswith("SKIPPED"):
            status = "[SKIP]"
        else:
            status = "[FAIL]"
        print(f"  {status} [{provider.upper()}]")
        print(f"    {result}")
        print()

    failures = [p for p, r in RESULTS.items() if r.startswith("FAILED")]
    if failures:
        print(f"WARNING: {len(failures)} provider(s) FAILED: {', '.join(failures)}")
        sys.exit(1)
    else:
        print("All available providers passed!")


if __name__ == "__main__":
    asyncio.run(main())
