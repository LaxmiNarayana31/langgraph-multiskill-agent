from langchain_core.tools import tool

from app.config.settings import settings


@tool
async def web_search_tool(query: str, max_results: int = 5) -> str:
    """Search the web for current information. Returns title, URL, and snippet for each result."""
    try:
        from tavily import TavilyClient  # noqa: PLC0415

        client = TavilyClient(api_key=settings.tavily_api_key)
        results = client.search(query, max_results=max_results)
        formatted = []
        for i, r in enumerate(results.get("results", []), 1):
            formatted.append(
                f"[Source {i}] {r.get('title', '')}\n"
                f"URL: {r.get('url', '')}\n"
                f"{r.get('content', '')[:500]}"
            )
        return "\n\n".join(formatted) if formatted else "No results found."
    except Exception as e:
        return f"Search error: {e}"
