"""
agent_node — THE SINGLE AGENT NODE.
Handles ALL skills. Reads active_skill, loads SkillDefinition, constructs
isolated LLM prompt, executes, returns response or tool calls.

CRITICAL: This node may ONLY read from:
  - state["active_skill"]
  - state["skill_states"][active_skill]   ← isolated namespace only
  - state["user_message"]
  - state["conversation_history"]         ← trimmed by token budget
  - state["routing_reason"]
  - state["skill_switched_this_turn"]
It must NOT access skill_states of any other skill.
"""
import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState
from app.config import settings
from app.services.token_budget import budget_manager, count_tokens


def _build_system_prompt(
    skill_id: str,
    skill_state: dict,
    previous_skill: str | None,
    switched: bool,
) -> str:
    """
    Dynamically construct the system prompt from:
    (a) active skill's system_prompt
    (b) active skill's private state serialised as a context block
    (c) optional handoff summary from previous skill
    """
    skill = skill_registry.get(skill_id)

    parts = [skill.system_prompt, "\n\n--- YOUR CURRENT SESSION STATE ---\n"]

    # Inject private state (ONLY this skill's state, never another's)
    clean_state = {k: v for k, v in skill_state.items() if not k.startswith("_")}
    parts.append(f"```json\n{json.dumps(clean_state, default=str, indent=2)}\n```")

    # Inject handoff summary from previous skill if we just switched
    if switched and previous_skill:
        handoff = skill_state.get("_handoff_summary", "")
        if handoff:
            parts.append(
                f"\n\n--- CONTEXT FROM PREVIOUS SESSION ({previous_skill}) ---\n{handoff}"
            )

    parts.append(
        "\n\nUpdate your session state JSON as you make progress. "
        "Keep responses in the required output format for your skill."
    )
    return "\n".join(parts)


async def agent_node(state: AgentState) -> dict:  # type: ignore[return]
    """Single agent node that handles all skills via dynamic configuration."""
    from langchain_anthropic import ChatAnthropic  # noqa: PLC0415
    from langchain_openai import ChatOpenAI  # noqa: PLC0415

    active_skill = state.get("active_skill") or "research_analyst"
    skill_def = skill_registry.get(active_skill)

    # ── Extract ONLY this skill's isolated state ──────────────────────────
    all_skill_states = state.get("skill_states", {})
    this_skill_state = all_skill_states.get(active_skill, skill_def.get_empty_state())
    # HARD RULE: never pass all_skill_states to LLM

    # ── Build system prompt dynamically ───────────────────────────────────
    system_prompt = _build_system_prompt(
        skill_id=active_skill,
        skill_state=this_skill_state,
        previous_skill=state.get("previous_skill"),
        switched=state.get("skill_switched_this_turn", False),
    )

    # ── Token budget: trim history to fit ─────────────────────────────────
    sp_tokens = count_tokens(system_prompt)
    state_tokens = count_tokens(json.dumps(this_skill_state, default=str))
    history_budget = budget_manager.compute_history_budget(sp_tokens, state_tokens)
    trimmed_history = budget_manager.trim_history(
        state.get("conversation_history", []),
        history_budget,
    )

    # ── Build messages for LLM ────────────────────────────────────────────
    messages: list = [SystemMessage(content=system_prompt)]
    messages.extend(trimmed_history)

    # Add tool results if any (from previous tool_executor pass)
    tool_results = state.get("tool_results") or []
    for result in tool_results:
        messages.append(
            ToolMessage(
                content=result.get("content", ""),
                tool_call_id=result.get("tool_call_id", ""),
            )
        )

    messages.append(HumanMessage(content=state["user_message"]))

    # ── Instantiate LLM with skill's tools bound ──────────────────────────
    if settings.llm_provider == "anthropic":
        llm = ChatAnthropic(model=settings.llm_model, max_tokens=2048)  # type: ignore[call-arg]
    else:
        llm = ChatOpenAI(model=settings.llm_model, max_tokens=2048)  # type: ignore[call-arg]

    if skill_def.tools:
        llm = llm.bind_tools(skill_def.tools)  # type: ignore[assignment]

    response = await llm.ainvoke(messages)

    # ── Parse response ────────────────────────────────────────────────────
    pending_tool_calls = None
    if hasattr(response, "tool_calls") and response.tool_calls:
        pending_tool_calls = [
            {"name": tc["name"], "args": tc["args"], "id": tc["id"]}
            for tc in response.tool_calls
        ]

    return {
        "llm_raw_response": str(response.content) if not pending_tool_calls else None,
        "pending_tool_calls": pending_tool_calls,
        "tool_results": None,  # reset for next pass
    }
