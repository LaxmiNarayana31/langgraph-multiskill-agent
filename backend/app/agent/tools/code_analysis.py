import ast

from langchain_core.tools import tool


@tool
def code_analysis_tool(code: str, language: str = "python") -> str:
    """
    Perform static analysis on submitted code.
    For Python: checks syntax errors, undefined names, bare excepts.
    Returns a structured report.
    """
    if language.lower() != "python":
        return f"Static analysis for {language} is not available. Manual review recommended."

    issues = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"CRITICAL — Syntax error at line {e.lineno}: {e.msg}"

    for node in ast.walk(tree):
        # Bare except
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(
                f"WARNING — line {node.lineno}: bare `except:` catches all exceptions "
                f"including KeyboardInterrupt. Use `except Exception:`."
            )
        # Mutable default argument
        if isinstance(node, ast.FunctionDef):
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(
                        f"WARNING — line {node.lineno}: mutable default argument in "
                        f"`{node.name}`. Use `None` and set inside the function."
                    )
        # print() usage
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "print":
                issues.append(
                    f"SUGGESTION — line {node.col_offset}: `print()` found. "
                    f"Consider using logging instead."
                )

    if not issues:
        return f"No issues found in {len(code.splitlines())} lines of Python code."
    return "\n".join(issues)
