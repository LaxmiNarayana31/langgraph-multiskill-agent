"""
skill_finaliser node — post-processes output according to skill output_format.
Adds skill-switch transition notifications.
Writes final_response and response_metadata.
"""
from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState


async def skill_finaliser_node(state: AgentState) -> dict:  # type: ignore[return]
    active_skill = state.get("active_skill") or "research_analyst"
    skill_def = skill_registry.get(active_skill)
    raw = state.get("llm_raw_response", "") or ""

    # Add transition notification on skill switch
    switch_prefix = ""
    if state.get("skill_switched_this_turn") and state.get("previous_skill"):
        prev = state["previous_skill"]
        assert prev is not None
        prev_def = skill_registry.get(prev)
        switch_prefix = (
            f"> **Switched to {skill_def.icon} {skill_def.display_name}**  "
            f"Your previous {prev_def.display_name} session is paused.\n\n"
        )

    final = switch_prefix + raw

    tokens_approx = len(final.split()) * 4 // 3  # rough estimate

    return {
        "final_response": final,
        "response_metadata": {
            "skill_id": active_skill,
            "skill_switched": bool(state.get("skill_switched_this_turn")),
            "previous_skill": state.get("previous_skill"),
            "tokens_used": tokens_approx,
            "output_format": skill_def.output_format,
        },
        "skill_switched_this_turn": False,  # reset
    }
