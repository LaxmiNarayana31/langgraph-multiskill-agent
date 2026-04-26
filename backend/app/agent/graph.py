"""
LangGraph StateGraph — the compiled graph.

Graph structure:
  START -> skill_router -> agent_node -> tool_executor (if tool_calls) -> agent_node (loop)
                                      -> skill_finaliser (if no tool_calls) -> END

THERE IS ONE agent_node. Routing to different nodes per skill is WRONG.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agent.nodes.agent_node import agent_node
from app.agent.nodes.skill_finaliser import skill_finaliser_node
from app.agent.nodes.skill_router import skill_router_node
from app.agent.nodes.tool_executor import tool_executor_node
from app.agent.state import AgentState
from app.config.settings import settings


def _route_agent_output(state: AgentState) -> str:
    """Conditional edge from agent_node."""
    if state.get("pending_tool_calls"):
        return "tool_executor"
    return "skill_finaliser"


def build_graph(checkpointer: object) -> object:
    graph: StateGraph = StateGraph(AgentState)

    graph.add_node("skill_router", skill_router_node)
    graph.add_node("agent_node", agent_node)
    graph.add_node("tool_executor", tool_executor_node)
    graph.add_node("skill_finaliser", skill_finaliser_node)

    graph.add_edge(START, "skill_router")
    graph.add_edge("skill_router", "agent_node")
    graph.add_conditional_edges(
        "agent_node",
        _route_agent_output,
        {"tool_executor": "tool_executor", "skill_finaliser": "skill_finaliser"},
    )
    graph.add_edge("tool_executor", "agent_node")
    graph.add_edge("skill_finaliser", END)

    return graph.compile(checkpointer=checkpointer)


# ==== Singleton graph + checkpointer ====
_compiled_graph: object | None = None
_checkpointer_ctx: object | None = None


async def get_graph() -> object:
    global _compiled_graph, _checkpointer_ctx
    if _compiled_graph is None:
        # AsyncPostgresSaver needs plain postgresql:// URL (not +psycopg)
        db_url = (
            f"postgresql://{settings.db_user}:{settings.db_password}"
            f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
        )
        # from_conn_string returns an async context manager
        _checkpointer_ctx = AsyncPostgresSaver.from_conn_string(db_url)
        checkpointer = await _checkpointer_ctx.__aenter__()
        await checkpointer.setup()
        _compiled_graph = build_graph(checkpointer)
    return _compiled_graph
