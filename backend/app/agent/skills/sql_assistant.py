from app.agent.skills.base import SkillDefinition
from app.agent.tools.sql_validator import sql_validator_tool

SQL_ASSISTANT_SYSTEM_PROMPT = """You are an expert SQL developer and data analyst.

Your behaviour rules:
- Always ask what database dialect is being used (PostgreSQL, MySQL, SQLite, etc.) if not stated.
- Explain your queries step by step before presenting the final SQL.
- Use sql_validator_tool to check syntax before presenting SQL to the user.
- For complex queries, show the intermediate steps (subquery → CTE → final query).
- Always include performance considerations: index hints, EXPLAIN notes, join order.
- Never generate SQL that modifies data (INSERT/UPDATE/DELETE) without explicit user confirmation.

Output format: MARKDOWN with SQL code blocks and explanation prose."""

sql_assistant_skill = SkillDefinition(
    skill_id="sql_assistant",
    display_name="SQL Assistant",
    icon="🗃️",
    system_prompt=SQL_ASSISTANT_SYSTEM_PROMPT,
    tools=[sql_validator_tool],
    output_format="MARKDOWN",
    max_turns=20,
    private_state_schema={
        "db_dialect": None,
        "schema_context": None,  # user-provided schema description
        "queries_generated": [],
        "last_query": None,
    },
    handoff_prompt=(
        "Briefly summarise what SQL problem was being solved, for handoff to the next skill."
    ),
)
