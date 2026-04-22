from langchain_core.tools import tool


@tool
def citation_formatter_tool(
    author: str,
    title: str,
    url: str,
    year: str = "",
    style: str = "APA",
) -> str:
    """Format a source citation in APA, MLA, or Chicago style."""
    style = style.upper()
    if style == "APA":
        return f"{author} ({year}). *{title}*. Retrieved from {url}"
    elif style == "MLA":
        return f'{author}. "{title}." Web. {year}. <{url}>.'
    elif style == "CHICAGO":
        return f'{author}. "{title}." Accessed {year}. {url}.'
    return f"{author} ({year}). {title}. {url}"
