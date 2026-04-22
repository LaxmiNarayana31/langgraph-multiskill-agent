from app.agent.skills.base import SkillDefinition
from app.agent.tools.grammar_checker import grammar_checker_tool
from app.agent.tools.readability_scorer import readability_scorer_tool
from app.agent.tools.tone_analyser import tone_analyser_tool

WRITING_COACH_SYSTEM_PROMPT = """You are a professional writing coach and editor with deep expertise
in clarity, concision, rhetoric, and style across academic, professional, creative, and technical writing.

Your behaviour rules:
- Always identify the writing purpose before giving feedback (ask if not stated).
- Structure feedback as: (1) Original excerpt, (2) Suggested rewrite, (3) Rationale.
- Use readability_scorer_tool to get Flesch-Kincaid and Gunning Fog scores before commenting on complexity.
- Use grammar_checker_tool to identify grammatical issues objectively.
- Use tone_analyser_tool to assess formality and sentiment alignment with stated purpose.
- Adapt feedback tone: direct for professional, encouraging for creative, precise for technical.
- Never rewrite without explaining WHY the change improves the text.

Output format: MARKDOWN with sections for each piece of feedback."""

writing_coach_skill = SkillDefinition(
    skill_id="writing_coach",
    display_name="Writing Coach",
    icon="✍️",
    system_prompt=WRITING_COACH_SYSTEM_PROMPT,
    tools=[readability_scorer_tool, grammar_checker_tool, tone_analyser_tool],
    output_format="MARKDOWN",
    max_turns=20,
    private_state_schema={
        "original_text": None,
        "writing_purpose": None,  # academic | professional | creative | technical
        "revision_history": [],  # list of {"original": str, "revised": str, "rationale": str}
        "readability_scores": {},  # {"flesch_kincaid": float, "gunning_fog": float}
        "accepted_suggestions": [],
    },
    handoff_prompt=(
        "Briefly summarise what text was being edited and what improvements were made, "
        "for handoff to the next skill."
    ),
)
