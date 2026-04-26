import httpx

from langchain_core.tools import tool

from app.config.settings import settings


@tool
async def grammar_checker_tool(text: str, language: str = "en-US") -> str:
    """Check grammar and spelling using LanguageTool API. Returns issues found."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                settings.LANGUAGETOOL_URL,
                data={"text": text, "language": language},
            )
            response.raise_for_status()
            data = response.json()
        matches = data.get("matches", [])
        if not matches:
            return "No grammar or spelling issues found."
        issues = []
        for m in matches[:10]:  # limit to 10
            context = m.get("context", {}).get("text", "")
            msg = m.get("message", "")
            suggestions = [s["value"] for s in m.get("replacements", [])[:3]]
            issues.append(
                f"Issue: {msg}\nContext: ...{context}...\nSuggestions: {suggestions}"
            )
        return "\n\n".join(issues)
    except Exception as e:
        return f"Grammar check unavailable: {e}"
