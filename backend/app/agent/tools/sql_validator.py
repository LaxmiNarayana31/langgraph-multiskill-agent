import re

from langchain_core.tools import tool


@tool
def sql_validator_tool(sql: str, dialect: str = "postgresql") -> str:
    """
    Validate SQL syntax with basic checks.
    Returns 'valid' or lists potential issues found.
    """
    sql_upper = sql.upper().strip()
    issues = []

    # Check for dangerous statements
    dangerous = [
        "DROP TABLE",
        "DROP DATABASE",
        "TRUNCATE",
        "DELETE FROM",
        "UPDATE ",
        "INSERT INTO",
    ]
    for d in dangerous:
        if d in sql_upper:
            issues.append(
                f"WARNING: Statement contains '{d}' — destructive operation detected."
            )

    # Check for unbalanced parentheses
    if sql.count("(") != sql.count(")"):
        issues.append("CRITICAL: Unbalanced parentheses.")

    # Check for common mistakes
    if (
        "WHERE" in sql_upper
        and "=" not in sql
        and "IN " not in sql_upper
        and "LIKE" not in sql_upper
    ):
        issues.append(
            "SUGGESTION: WHERE clause found but no comparison operator detected."
        )

    # Check for SELECT *
    if re.search(r"SELECT\s+\*", sql_upper):
        issues.append(
            "SUGGESTION: SELECT * can be expensive on large tables. "
            "Consider selecting specific columns."
        )

    if not issues:
        return f"SQL appears syntactically valid ({dialect} dialect). No issues detected."
    return "\n".join(issues)
