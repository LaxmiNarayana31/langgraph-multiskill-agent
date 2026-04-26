"""
tool_executor node — executes tool calls from agent_node and returns results.
Loops back to agent_node after execution.
"""
from langchain_core.tools import BaseTool

from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState


async def tool_executor_node(state: AgentState) -> dict:  # type: ignore[return]
    """Execute pending tool calls for the active skill's tool set."""
    active_skill = state.get("active_skill") or "research_analyst"
    skill_def = skill_registry.get(active_skill)
    tool_map: dict[str, BaseTool] = {t.name: t for t in skill_def.tools}

    pending = state.get("pending_tool_calls") or []
    results = []
    for call in pending:
        tool = tool_map.get(call["name"])
        if not tool:
            results.append(
                {
                    "tool_call_id": call["id"],
                    "name": call["name"],
                    "content": f"Error: tool '{call['name']}' not found for skill '{active_skill}'",
                }
            )
            continue
        try:
            output = await tool.ainvoke(call["args"])
            results.append({"tool_call_id": call["id"], "name": call["name"], "content": str(output)})
        except Exception as e:
            results.append({"tool_call_id": call["id"], "name": call["name"], "content": f"Tool error: {e}"})

    return {
        "tool_results": results,
        # Keep pending_tool_calls so agent_node can reconstruct the AIMessage
    }
