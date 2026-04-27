import json
import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import get_graph
from app.agent.state import AgentState
from app.config import get_db
from app.schemas import ChatRequest
from app.services.conversation_service import get_or_create_conversation, record_turn
from app.services.skill_session_service import (
    close_skill_session,
    increment_turn,
    open_skill_session,
)

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


def _sse(data: dict) -> str:
    """Format a dict as an SSE data line."""
    return f"data: {json.dumps(data, default=str)}\n\n"


@router.post("/chat")
async def chat(
    request: ChatRequest, db: AsyncSession = Depends(get_db)
) -> StreamingResponse:
    """Stream agent response via Server-Sent Events."""
    conversation_id = request.conversation_id or str(uuid.uuid4())

    # Upsert conversation record
    convo = await get_or_create_conversation(db, conversation_id)

    async def event_stream():  # type: ignore[return]
        # Dedicated DB session to prevent concurrency crash on save
        from app.config import AsyncSessionLocal
        
        graph = await get_graph()
        config = {"configurable": {"thread_id": conversation_id}, "recursion_limit": 25}

        # Get current state from checkpoint
        try:
            current_state_snapshot = await graph.aget_state(config)
            current_state = (
                current_state_snapshot.values if current_state_snapshot else {}
            )
        except Exception:
            current_state = {}

        input_state: AgentState = {
            "conversation_id": conversation_id,
            "user_message": request.message,
            "conversation_history": current_state.get("conversation_history", [])
            + [HumanMessage(content=request.message)],
            "active_skill": request.force_skill or current_state.get("active_skill"),
            "previous_skill": current_state.get("previous_skill"),
            "skill_switch_count": current_state.get("skill_switch_count", 0),
            "routing_reason": None,
            "skill_switched_this_turn": False,
            "skill_states": current_state.get("skill_states", {}),
            "pending_tool_calls": None,
            "tool_results": None,
            "llm_raw_response": None,
            "final_response": None,
            "response_metadata": None,
            "_tool_iterations": 0,
        }

        logger.info("==== CHAT START | conv=%s | msg=%s ====", conversation_id, request.message[:80])
        yield _sse({"event": "start", "conversation_id": conversation_id})

        final_state = None
        # Capture skill_states from skill_router output so we can read
        # the generated handoff_summary and final_skill_state on skill switch.
        live_skill_states: dict = input_state.get("skill_states", {})

        async for event in graph.astream(
            input_state, config=config, stream_mode="updates"
        ):
            for node_name, node_output in event.items():

                # ==== skill_router ====
                if node_name == "skill_router":
                    # Capture updated skill_states (contains _handoff_summary for prev skill)
                    if node_output.get("skill_states"):
                        live_skill_states = node_output["skill_states"]
                    detail = {
                        "event": "node_update",
                        "node": "skill_router",
                        "active_skill": node_output.get("active_skill"),
                        "previous_skill": node_output.get("previous_skill"),
                        "skill_switched": node_output.get("skill_switched_this_turn", False),
                        "routing_reason": node_output.get("routing_reason"),
                    }
                    logger.info(
                        "  [skill_router] skill=%s switched=%s reason=%s",
                        detail["active_skill"], detail["skill_switched"], detail["routing_reason"],
                    )
                    yield _sse(detail)

                # ==== agent_node ====
                elif node_name == "agent_node":
                    tool_calls = node_output.get("pending_tool_calls") or []
                    tool_names = [tc["name"] for tc in tool_calls] if tool_calls else []
                    raw_preview = (node_output.get("llm_raw_response") or "")[:200]
                    detail = {
                        "event": "node_update",
                        "node": "agent_node",
                        "has_tool_calls": bool(tool_calls),
                        "tool_calls": tool_names,
                        "tokens_used": node_output.get("actual_tokens_used", 0),
                        "tool_iteration": node_output.get("_tool_iterations", 0),
                        "response_preview": raw_preview if not tool_calls else None,
                    }
                    if tool_calls:
                        logger.info(
                            "  [agent_node] calling tools: %s (iter=%d, tokens=%d)",
                            tool_names, detail["tool_iteration"], detail["tokens_used"],
                        )
                    else:
                        logger.info(
                            "  [agent_node] text response (%d tokens): %s...",
                            detail["tokens_used"], raw_preview[:80],
                        )
                    yield _sse(detail)

                # ==== tool_executor ====
                elif node_name == "tool_executor":
                    results = node_output.get("tool_results") or []
                    summaries = [
                        {"tool": r.get("name", "?"), "length": len(r.get("content", ""))}
                        for r in results
                    ]
                    detail = {
                        "event": "node_update",
                        "node": "tool_executor",
                        "results_count": len(results),
                        "results_summary": summaries,
                    }
                    logger.info("  [tool_executor] %d results: %s", len(results), summaries)
                    yield _sse(detail)

                # ==== skill_finaliser ====
                elif node_name == "skill_finaliser":
                    if node_output.get("final_response"):
                        final_state = node_output
                    detail = {
                        "event": "node_update",
                        "node": "skill_finaliser",
                        "has_response": bool(node_output.get("final_response")),
                        "response_length": len(node_output.get("final_response", "")),
                    }
                    logger.info(
                        "  [skill_finaliser] response_len=%d",
                        detail["response_length"],
                    )
                    yield _sse(detail)

                else:
                    yield _sse({"event": "node_update", "node": node_name})

        if final_state:
            meta = final_state.get("response_metadata", {}) or {}
            skill_id = meta.get("skill_id", "")
            skill_switched = meta.get("skill_switched", False)
            previous_skill = meta.get("previous_skill")
            tokens_used = meta.get("tokens_used", 0)

            response_payload = {
                "event": "final_response",
                "conversation_id": conversation_id,
                "response": final_state["final_response"],
                "active_skill": skill_id,
                "skill_switched": skill_switched,
                "previous_skill": previous_skill,
                "tokens_used": tokens_used,
                "output_format": meta.get("output_format", "MARKDOWN"),
            }
            logger.info(
                "==== CHAT DONE | skill=%s | tokens=%d | switched=%s ====",
                skill_id, tokens_used, skill_switched,
            )
            logger.info(
                "\n╔══════════════ FINAL RESPONSE ══════════════╗\n%s\n╚════════════════════════════════════════════╝",
                final_state["final_response"],
            )
            yield _sse(response_payload)

            # ==== Update conversation metadata ====
            async with AsyncSessionLocal() as stream_db:
                from app.services.conversation_service import get_or_create_conversation
                convo_refresh = await get_or_create_conversation(stream_db, conversation_id)
                
                await record_turn(
                    stream_db,
                    convo_refresh,
                    skill_id=skill_id,
                    tokens_used=tokens_used,
                    skill_switched=skill_switched,
                    previous_skill=previous_skill,
                )

                # ==== Track skill sessions ====
                if skill_switched and previous_skill:
                    # Use live_skill_states (captured from skill_router output)
                    # which contains the generated _handoff_summary and private state.
                    prev_skill_state = live_skill_states.get(previous_skill, {})
                    await close_skill_session(
                        stream_db,
                        conversation_id=conversation_id,
                        skill_id=previous_skill,
                        final_state={k: v for k, v in prev_skill_state.items() if not k.startswith("_")},
                        handoff_summary=prev_skill_state.get("_handoff_summary"),
                    )
                    if skill_id:
                        await open_skill_session(stream_db, conversation_id, skill_id)
                        # Count the first turn of the new skill session
                        await increment_turn(stream_db, conversation_id, skill_id)
                elif skill_id and convo_refresh.total_turns == 1:
                    # First ever turn — open session and count it
                    await open_skill_session(stream_db, conversation_id, skill_id)
                    await increment_turn(stream_db, conversation_id, skill_id)
                elif skill_id:
                    await increment_turn(stream_db, conversation_id, skill_id)
        else:
            logger.warning("==== CHAT DONE | NO final_response captured ====")
            yield _sse({"event": "error", "message": "Agent did not produce a final response"})

        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
