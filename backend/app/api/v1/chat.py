import json
import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import get_graph
from app.agent.state import AgentState
from app.database import get_db
from app.schemas import ChatRequest
from app.services.conversation_service import get_or_create_conversation, record_turn
from app.services.skill_session_service import (
    close_skill_session,
    increment_turn,
    open_skill_session,
)

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat")
async def chat(
    request: ChatRequest, db: AsyncSession = Depends(get_db)
) -> StreamingResponse:
    """Stream agent response via Server-Sent Events."""
    conversation_id = request.conversation_id or str(uuid.uuid4())

    # Upsert conversation record
    convo = await get_or_create_conversation(db, conversation_id)

    async def event_stream():  # type: ignore[return]
        graph = await get_graph()
        config = {"configurable": {"thread_id": conversation_id}}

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
        }

        yield f"data: {json.dumps({'event': 'start', 'conversation_id': conversation_id})}\n\n"

        final_state = None
        async for event in graph.astream(
            input_state, config=config, stream_mode="updates"
        ):
            for node_name, node_output in event.items():
                yield f"data: {json.dumps({'event': 'node_update', 'node': node_name})}\n\n"
                if node_name == "skill_finaliser" and node_output.get("final_response"):
                    final_state = node_output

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
            yield f"data: {json.dumps(response_payload)}\n\n"

            # ── Update conversation metadata ──────────────────────────────
            await record_turn(
                db,
                convo,
                skill_id=skill_id,
                tokens_used=tokens_used,
                skill_switched=skill_switched,
                previous_skill=previous_skill,
            )

            # ── Track skill sessions ──────────────────────────────────────
            if skill_switched and previous_skill:
                # Close the previous skill's session
                await close_skill_session(
                    db,
                    conversation_id=conversation_id,
                    skill_id=previous_skill,
                    handoff_summary=input_state["skill_states"]
                    .get(previous_skill, {})
                    .get("_handoff_summary"),
                )
                # Open a new session for the new skill
                if skill_id:
                    await open_skill_session(db, conversation_id, skill_id)
            elif skill_id and convo.total_turns == 1:
                # First turn ever — open the initial skill session
                await open_skill_session(db, conversation_id, skill_id)
            elif skill_id:
                await increment_turn(db, conversation_id, skill_id)

        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
