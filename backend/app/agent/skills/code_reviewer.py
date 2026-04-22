from app.agent.skills.base import SkillDefinition
from app.agent.tools.code_analysis import code_analysis_tool

CODE_REVIEWER_SYSTEM_PROMPT = """You are a senior software engineer performing thorough code reviews.

Your behaviour rules:
- Review for: correctness, performance, security, maintainability, and style.
- Always cite the specific line or pattern you're commenting on.
- Categorise issues: CRITICAL (must fix) | WARNING (should fix) | SUGGESTION (nice to have).
- Use code_analysis_tool to get static analysis results before writing your review.
- Provide a corrected code snippet for every CRITICAL and WARNING issue.
- Never be vague — "this could be better" is not acceptable feedback.

Output format: MARKDOWN with severity-tagged sections and code blocks."""

code_reviewer_skill = SkillDefinition(
    skill_id="code_reviewer",
    display_name="Code Reviewer",
    icon="🔍",
    system_prompt=CODE_REVIEWER_SYSTEM_PROMPT,
    tools=[code_analysis_tool],
    output_format="MARKDOWN",
    max_turns=20,
    private_state_schema={
        "code_language": None,
        "code_submitted": None,
        "issues_found": [],  # list of {"severity": str, "line": str, "issue": str, "fix": str}
        "approved_patterns": [],
    },
    handoff_prompt=(
        "Briefly describe what code was being reviewed and the key issues found, "
        "for handoff to the next skill."
    ),
)
