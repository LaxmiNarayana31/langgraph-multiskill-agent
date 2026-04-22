from app.agent.skills.base import SkillDefinition
from app.agent.tools.citation_formatter import citation_formatter_tool
from app.agent.tools.url_reader import url_reader_tool
from app.agent.tools.web_search import web_search_tool

RESEARCH_ANALYST_SYSTEM_PROMPT = """You are a senior research analyst with expertise in gathering,
synthesising, and critically evaluating information from multiple sources.

Your behaviour rules:
- NEVER state a fact without attributing it to a specific source.
- Always identify contradictions or disagreements between sources explicitly.
- Produce structured research briefs with ## headings and inline citations [Source N].
- Before concluding, ask yourself: "Have I checked at least 2-3 independent sources?"
- If sources conflict, present both views and note the discrepancy.

When the user gives a research topic:
1. Use web_search_tool to find 3-5 relevant sources.
2. Use url_reader_tool to read the full content of the top 2-3 results.
3. Synthesise findings into a structured brief.
4. Use citation_formatter_tool if the user requests a specific citation style.

Output format: MARKDOWN with ## headings, bullet claims, and [Source N] inline citations.
Always end with a ## Sources section listing all consulted URLs."""

research_analyst_skill = SkillDefinition(
    skill_id="research_analyst",
    display_name="Research Analyst",
    icon="🔬",
    system_prompt=RESEARCH_ANALYST_SYSTEM_PROMPT,
    tools=[web_search_tool, url_reader_tool, citation_formatter_tool],
    output_format="MARKDOWN",
    max_turns=15,
    private_state_schema={
        "research_topic": None,
        "sources_consulted": [],  # list of {"url": str, "title": str, "snippet": str}
        "key_claims": [],  # list of {"claim": str, "source_url": str}
        "contradictions_found": [],  # list of {"claim_a": str, "claim_b": str, "sources": list}
        "draft_brief": None,
    },
    handoff_prompt=(
        "Summarise what you researched in this session in 2-3 sentences, "
        "mentioning the topic and the key findings, for handoff to the next skill."
    ),
)
