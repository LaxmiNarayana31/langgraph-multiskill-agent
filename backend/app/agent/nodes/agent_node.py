"""
agent_node — THE SINGLE AGENT NODE.
Handles ALL skills. Reads active_skill, loads SkillDefinition, constructs
isolated LLM prompt, executes, returns response or tool calls.

CRITICAL: This node may ONLY read from:
  - state["active_skill"]
  - state["skill_states"][active_skill]   <- isolated namespace only
  - state["user_message"]
  - state["conversation_history"]         <- trimmed by token budget
  - state["routing_reason"]
  - state["skill_switched_this_turn"]
It must NOT access skill_states of any other skill.
"""
import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState
from app.services.llm_factory import get_llm
from app.services.token_budget import budget_manager, estimate_tokens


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


async def agent_node(state: AgentState) -> dict:
    """Single agent node that handles all skills via dynamic configuration."""
    active_skill = state.get("active_skill") or "research_analyst"
    skill_def = skill_registry.get(active_skill)

    # ==== Guard: cap tool-calling loops ====
    MAX_TOOL_ITERATIONS = 5
    tool_iter = state.get("_tool_iterations", 0)

    # ==== Extract ONLY this skill's isolated state ====
    all_skill_states = state.get("skill_states", {})
    this_skill_state = all_skill_states.get(active_skill, skill_def.get_empty_state())

    # ==== Build system prompt dynamically ====
    system_prompt = _build_system_prompt(
        skill_id=active_skill,
        skill_state=this_skill_state,
        previous_skill=state.get("previous_skill"),
        switched=state.get("skill_switched_this_turn", False),
    )

    # ==== Calculate token budget for history (rough pre-call estimate) ====
    sp_tokens = estimate_tokens(system_prompt)
    skill_state_str = json.dumps(this_skill_state, default=str)
    ss_tokens = estimate_tokens(skill_state_str)
    history_budget = budget_manager.compute_history_budget(sp_tokens, ss_tokens)

    # ==== Get conversation history and compress if needed ====
    raw_history = state.get("conversation_history", [])
    # Use actual LLM-reported tokens for compression decision when available
    prev_actual = state.get("actual_tokens_used") or 0
    if budget_manager.should_compress_history(raw_history, actual_tokens=prev_actual):
        raw_history = budget_manager.compress_history(raw_history)

    # ==== Trim history by token budget ====
    trimmed_history = budget_manager.trim_history(raw_history, history_budget)

    # ==== Build messages for LLM ====
    messages: list = [SystemMessage(content=system_prompt)]
    messages.extend(trimmed_history)

    # Add tool results if any (from previous tool_executor pass)
    # Groq requires: AIMessage(tool_calls=[...]) → ToolMessage(...)
    tool_results = state.get("tool_results") or []
    if tool_results:
        # Reconstruct the AIMessage that triggered the tool calls
        pending = state.get("pending_tool_calls") or []
        if pending:
            messages.append(
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": tc["name"], "args": tc["args"], "id": tc["id"]}
                        for tc in pending
                    ],
                )
            )
        for result in tool_results:
            messages.append(
                ToolMessage(
                    content=result.get("content", ""),
                    tool_call_id=result.get("tool_call_id", ""),
                    name=result.get("name", ""),
                )
            )

    # NOTE: user_message is already in conversation_history (appended by chat.py)
    # so we do NOT add it again here to avoid double-prompting.

    llm_base = get_llm(max_tokens=2048)

    if skill_def.tools:
        llm_with_tools = llm_base.bind_tools(skill_def.tools)
    else:
        llm_with_tools = llm_base

    # Groq sometimes rejects calls when the model hallucinates non-existent
    # tools (web_browser.open, repo_browser.open_file, etc.).  Catch ALL
    # tool_use_failed variants and retry without tools.
    try:
        response = await llm_with_tools.ainvoke(messages)
    except Exception as e:
        err_str = str(e).lower()
        if "tool_use_failed" in err_str or "not in request.tools" in err_str or "tool choice is none" in err_str:
            # Retry without tools — force a text synthesis
            synth_msg = HumanMessage(
                content="Synthesize a comprehensive answer from the information gathered so far."
            )
            try:
                response = await llm_base.ainvoke(messages + [synth_msg])
            except Exception:
                # Even the retry failed — return a hard-coded fallback
                from langchain_core.messages import AIMessage as _AI
                response = _AI(
                    content="I gathered relevant information but encountered a processing error. "
                    "Please try rephrasing your question or try again."
                )
        else:
            raise

    # ==== Parse response ====
    # Filter tool calls to ONLY include tools registered for this skill.
    # Models like gpt-oss-120b sometimes hallucinate built-in tools
    # (e.g. web_browser.open) that are not in our tool set.
    valid_tool_names = {t.name for t in skill_def.tools} if skill_def.tools else set()

    pending_tool_calls = None
    if hasattr(response, "tool_calls") and response.tool_calls:
        valid_calls = [
            {"name": tc["name"], "args": tc["args"], "id": tc["id"]}
            for tc in response.tool_calls
            if tc["name"] in valid_tool_names
        ]
        pending_tool_calls = valid_calls if valid_calls else None

    # ==== Force stop tool loop after MAX_TOOL_ITERATIONS ====
    if pending_tool_calls and tool_iter >= MAX_TOOL_ITERATIONS:
        # Model wants more tools but we've hit the limit.
        # Its response.content is empty, so we make a final call WITHOUT tools
        # to force a text synthesis from the conversation so far.
        messages.append(HumanMessage(
            content="You have gathered enough information. Now synthesize a comprehensive answer."
        ))
        response = await llm_base.ainvoke(messages)
        pending_tool_calls = None

    actual_tokens_used = 0
    if hasattr(response, "usage_metadata") and response.usage_metadata:
        actual_tokens_used = response.usage_metadata.get("total_tokens", 0)
    elif hasattr(response, "response_metadata") and "token_usage" in response.response_metadata:
        actual_tokens_used = response.response_metadata["token_usage"].get("total_tokens", 0)

    # Record actual usage for cumulative tracking
    budget_manager.record_actual_usage(actual_tokens_used)

    return {
        "llm_raw_response": str(response.content) if not pending_tool_calls else None,
        "pending_tool_calls": pending_tool_calls,
        "tool_results": None,  # reset for next pass
        "actual_tokens_used": actual_tokens_used,
        "_tool_iterations": tool_iter + 1 if pending_tool_calls else 0,
    }
