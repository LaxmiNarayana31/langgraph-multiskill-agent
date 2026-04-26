import operator
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage


class ResponseMeta(TypedDict):
    skill_id: str
    skill_switched: bool
    previous_skill: Optional[str]
    tokens_used: int
    output_format: str  # MARKDOWN | STRUCTURED | PLAIN


class AgentState(TypedDict):
    # ==== Shared (read/write by all nodes) ====
    conversation_id: str
    user_message: str
    conversation_history: Annotated[list[BaseMessage], operator.add]
    final_response: Optional[str]
    response_metadata: Optional[ResponseMeta]

    # ==== Skill routing (written by skill_router, read by agent_node) ====
    active_skill: Optional[str]  # skill_id e.g. "research_analyst"
    previous_skill: Optional[str]
    skill_switch_count: int
    routing_reason: Optional[str]
    skill_switched_this_turn: bool

    # ==== Per-skill isolated state namespaces ====
    # RULE: agent_node reads ONLY skill_states[active_skill].
    # No node may read another skill's namespace.
    skill_states: dict[str, dict]

    # ==== Internal (written by agent_node, read by tool_executor) ====
    pending_tool_calls: Optional[list[dict]]  # serialised tool calls from LLM
    tool_results: Optional[list[dict]]  # results from tool_executor
    llm_raw_response: Optional[str]  # raw assistant message content
    actual_tokens_used: Optional[int]
    _tool_iterations: int  # counts agent→tool→agent loops; reset each turn
