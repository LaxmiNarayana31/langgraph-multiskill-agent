import json
import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import get_graph
from app.agent.state import AgentState
from app.database import get_db
from app.models import Conversation
from app.schemas import ChatRequest

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat")
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)) -> StreamingResponse:
    """Stream agent response via Server-Sent Events."""
    conversation_id = request.conversation_id or str(uuid.uuid4())

    # Upsert conversation record
    result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id)
    )
    convo = result.scalar_one_or_none()
    if not convo:
        convo = Conversation(conversation_id=conversation_id)
        db.add(convo)
        await db.commit()

    async def event_stream():  # type: ignore[return]
        graph = await get_graph()
        config = {"configurable": {"thread_id": conversation_id}}

        # Get current state from checkpoint
        try:
            current_state_snapshot = await graph.aget_state(config)
            current_state = current_state_snapshot.values if current_state_snapshot else {}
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
        async for event in graph.astream(input_state, config=config, stream_mode="updates"):
            for node_name, node_output in event.items():
                yield f"data: {json.dumps({'event': 'node_update', 'node': node_name})}\n\n"
                if node_name == "skill_finaliser" and node_output.get("final_response"):
                    final_state = node_output

        if final_state:
            meta = final_state.get("response_metadata", {}) or {}
            response_payload = {
                "event": "final_response",
                "conversation_id": conversation_id,
                "response": final_state["final_response"],
                "active_skill": meta.get("skill_id", ""),
                "skill_switched": meta.get("skill_switched", False),
                "previous_skill": meta.get("previous_skill"),
                "tokens_used": meta.get("tokens_used", 0),
                "output_format": meta.get("output_format", "MARKDOWN"),
            }
            yield f"data: {json.dumps(response_payload)}\n\n"

            # Update conversation metadata
            convo.total_turns = (convo.total_turns or 0) + 1
            convo.active_skill = meta.get("skill_id")
            convo.token_usage_total = (convo.token_usage_total or 0) + meta.get("tokens_used", 0)
            if meta.get("skill_switched"):
                convo.skill_switch_history = (convo.skill_switch_history or []) + [
                    {
                        "from": meta.get("previous_skill"),
                        "to": meta.get("skill_id"),
                        "turn": convo.total_turns,
                    }
                ]
            await db.commit()

        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
