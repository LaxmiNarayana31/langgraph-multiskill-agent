"""
skill_router node — classifies user intent and sets active_skill in state.

RULES:
- This node does NOT invoke the full LLM if avoidable.
- It writes ONLY: active_skill, previous_skill, skill_switch_count,
  routing_reason, skill_switched_this_turn.
- It does NOT branch to different agent nodes. There is ONE agent_node.
- On skill switch: it writes the old skill's handoff_summary into skill_states.
- Enforces max_turns per skill — forces switch when limit reached.
"""
import json

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.language_models import BaseChatModel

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


def _get_skill_turn_count(state: AgentState, skill_id: str) -> int:
    """Count how many turns the current skill has been active."""
    skill_state = state.get("skill_states", {}).get(skill_id, {})
    return skill_state.get("_turn_count", 0)


async def skill_router_node(state: AgentState) -> dict:  # type: ignore[return]
    """Lightweight router — classifies intent, sets active_skill, enforces max_turns."""
    current_skill = state.get("active_skill")
    user_message = state["user_message"]

    # ==== Enforce max_turns per skill ====
    if current_skill:
        skill_def = skill_registry.get(current_skill)
        turn_count = _get_skill_turn_count(state, current_skill)
        if turn_count >= skill_def.max_turns:
            # Force switch: pick a different skill via LLM
            other_skills = [s for s in skill_registry.list_skills() if s.skill_id != current_skill]
            if other_skills:
                target_skill = await _pick_best_skill(user_message, other_skills)
                updated_skill_states = dict(state.get("skill_states", {}))

                # Generate handoff summary from exhausted skill
                prev_state = updated_skill_states.get(current_skill, {})
                if prev_state:
                    llm = get_router_llm(max_tokens=256)
                    handoff = await _generate_handoff_summary(
                        llm, skill_def.handoff_prompt, prev_state
                    )
                    updated_skill_states[current_skill] = {
                        **prev_state,
                        "_handoff_summary": handoff,
                    }

                # Initialise target skill state if needed
                if target_skill not in updated_skill_states:
                    target_def = skill_registry.get(target_skill)
                    updated_skill_states[target_skill] = target_def.get_empty_state()

                return {
                    "active_skill": target_skill,
                    "previous_skill": current_skill,
                    "skill_switch_count": state.get("skill_switch_count", 0) + 1,
                    "routing_reason": f"Skill '{current_skill}' reached max_turns ({skill_def.max_turns}). Switching.",
                    "skill_switched_this_turn": True,
                    "skill_states": updated_skill_states,
                }

    # ==== Normal routing via LLM classifier ====
    skill_list = "\n".join(
        f"- {s.skill_id}: {s.display_name} — {s.system_prompt[:80]}..."
        for s in skill_registry.list_skills()
    )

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

    # ==== On switch: generate handoff summary ====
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

    # ==== Increment turn count for the active skill ====
    target_state = updated_skill_states[target_skill]
    target_state["_turn_count"] = target_state.get("_turn_count", 0) + 1
    updated_skill_states[target_skill] = target_state

    return {
        "active_skill": target_skill,
        "previous_skill": current_skill if switched else state.get("previous_skill"),
        "skill_switch_count": state.get("skill_switch_count", 0) + (1 if switched else 0),
        "routing_reason": decision.get("reason", ""),
        "skill_switched_this_turn": switched,
        "skill_states": updated_skill_states,
    }


async def _pick_best_skill(user_message: str, candidates: list) -> str:
    """Quick classification when forced to switch away from exhausted skill."""
    llm = get_router_llm(max_tokens=128)
    skill_list = "\n".join(f"- {s.skill_id}: {s.display_name}" for s in candidates)
    response = await llm.ainvoke(
        [
            SystemMessage(
                content=(
                    "Pick the best skill for the user's message. "
                    f"Available:\n{skill_list}\n\n"
                    "Respond with ONLY the skill_id, nothing else."
                )
            ),
            HumanMessage(content=user_message),
        ]
    )
    raw = str(response.content).strip()
    valid_ids = {s.skill_id for s in candidates}
    if raw in valid_ids:
        return raw
    return candidates[0].skill_id  # fallback to first


async def _generate_handoff_summary(
    llm: object, handoff_prompt: str, skill_state: dict
) -> str:
    """Generate a brief handoff summary from the previous skill's private state."""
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
