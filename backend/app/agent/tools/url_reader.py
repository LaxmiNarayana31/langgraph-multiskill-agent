import httpx
from bs4 import BeautifulSoup
from langchain_core.tools import tool


@tool
async def url_reader_tool(url: str) -> str:
    """Fetch the content of a URL and extract the main readable text."""
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        return text[:4000]  # limit to 4k chars
    except Exception as e:
        return f"URL read error: {e}"
