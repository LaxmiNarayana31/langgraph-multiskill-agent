"""
skill_router node — classifies user intent and sets active_skill in state.

RULES:
- This node does NOT invoke the full LLM if avoidable.
- It writes ONLY: active_skill, previous_skill, skill_switch_count,
  routing_reason, skill_switched_this_turn.
- It does NOT branch to different agent nodes. There is ONE agent_node.
- On skill switch: it writes the old skill's handoff_summary into skill_states.
"""
import json

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState
from app.services.llm_factory import get_router_llm

ROUTER_SYSTEM_PROMPT = """You are a lightweight intent classifier for a multi-skill AI assistant.

Available skills:
{skill_list}

Given the user's message and the currently active skill, decide:
1. Should we CONTINUE with the current skill?
2. Should we SWITCH to a different skill?

Rules:
- If the message is contextually coherent with the current skill's domain, continue.
- If the message clearly belongs to a different skill's domain, switch.
- If ambiguous, continue with the current skill.
- If no skill is active, pick the best fit.

Respond ONLY with valid JSON (no markdown, no preamble):
{{
  "action": "continue" | "switch",
  "target_skill": "<skill_id>",
  "reason": "<one sentence explanation>"
}}"""


async def skill_router_node(state: AgentState) -> dict:  # type: ignore[return]
    """Lightweight router — classifies intent, sets active_skill."""
    current_skill = state.get("active_skill")
    user_message = state["user_message"]

    skill_list = "\n".join(
        f"- {s.skill_id}: {s.display_name} — {s.system_prompt[:80]}..."
        for s in skill_registry.list_skills()
    )

    # Use the cheap/fast router model (auto-selected per provider)
    llm = get_router_llm(max_tokens=256)

    prompt = ROUTER_SYSTEM_PROMPT.format(skill_list=skill_list)
    context = (
        f"Current active skill: {current_skill or 'none'}\n"
        f"User message: {user_message}"
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=prompt),
            HumanMessage(content=context),
        ]
    )

    raw_content = str(response.content).strip()

    # Strip markdown fences if the model wrapped JSON in ```json ... ```
    if raw_content.startswith("```"):
        raw_content = raw_content.split("```")[1]
        if raw_content.startswith("json"):
            raw_content = raw_content[4:]

    try:
        decision = json.loads(raw_content)
    except (json.JSONDecodeError, ValueError):
        # Fallback: continue with current skill or default to research_analyst
        decision = {
            "action": "continue",
            "target_skill": current_skill or "research_analyst",
            "reason": "Router parse error — defaulting.",
        }

    target_skill = decision.get("target_skill", current_skill or "research_analyst")

    # Validate that target_skill is a known skill; fall back if not
    if target_skill not in skill_registry.skill_ids():
        target_skill = current_skill or "research_analyst"

    switched = (target_skill != current_skill) and (current_skill is not None)

    # On switch: generate handoff summary from previous skill's private state
    updated_skill_states = dict(state.get("skill_states", {}))
    if switched and current_skill:
        prev_state = updated_skill_states.get(current_skill, {})
        if prev_state:
            skill_def = skill_registry.get(current_skill)
            handoff = await _generate_handoff_summary(
                llm, skill_def.handoff_prompt, prev_state
            )
            updated_skill_states[current_skill] = {
                **prev_state,
                "_handoff_summary": handoff,
            }

    # Ensure target skill has an initialised state namespace
    if target_skill not in updated_skill_states:
        skill_def = skill_registry.get(target_skill)
        updated_skill_states[target_skill] = skill_def.get_empty_state()

    return {
        "active_skill": target_skill,
        "previous_skill": current_skill if switched else state.get("previous_skill"),
        "skill_switch_count": state.get("skill_switch_count", 0) + (1 if switched else 0),
        "routing_reason": decision.get("reason", ""),
        "skill_switched_this_turn": switched,
        "skill_states": updated_skill_states,
    }


async def _generate_handoff_summary(
    llm: object, handoff_prompt: str, skill_state: dict
) -> str:
    """Generate a brief handoff summary from the previous skill's private state."""
    from langchain_core.language_models import BaseChatModel  # noqa: PLC0415

    assert isinstance(llm, BaseChatModel)
    response = await llm.ainvoke(
        [
            SystemMessage(content=handoff_prompt),
            HumanMessage(
                content=(
                    f"Current skill state:\n"
                    f"{json.dumps(skill_state, default=str, indent=2)}"
                )
            ),
        ]
    )
    return str(response.content)
