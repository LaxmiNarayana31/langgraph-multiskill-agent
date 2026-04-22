"""
Streamlit frontend for Eerly Multi-Skill Agent.
Features:
- Single persistent chat timeline (all skills, all messages)
- Animated skill badge showing active skill with icon
- Collapsible skill session sidebar (turn counts, timestamps, private state summaries)
- Skill-aware message rendering (colour-coded by skill)
- MARKDOWN rendered with st.markdown, STRUCTURED as JSON, PLAIN as st.write
- Manual skill override selectbox in sidebar
- Live token counter broken down by skill
- New conversation / reset button
"""
import json
import os
import uuid

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Skill colour map for message differentiation
SKILL_COLORS = {
    "research_analyst": "#1D9E75",
    "writing_coach": "#534AB7",
    "code_reviewer": "#D85A30",
    "sql_assistant": "#185FA5",
}
SKILL_ICONS = {
    "research_analyst": "🔬",
    "writing_coach": "✍️",
    "code_reviewer": "🔍",
    "sql_assistant": "🗃️",
}

st.set_page_config(
    page_title="Eerly Multi-Skill Agent",
    page_icon="🤖",
    layout="wide",
)

# ── Custom CSS for premium look ───────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .skill-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.5px;
        margin-bottom: 4px;
    }

    .stChatMessage {
        border-radius: 12px !important;
    }

    .transition-banner {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border-left: 3px solid #7c3aed;
        padding: 10px 16px;
        border-radius: 8px;
        margin: 8px 0;
        font-size: 13px;
        color: #c4b5fd;
    }

    .token-meter {
        background: #f0f0f0;
        border-radius: 4px;
        height: 6px;
        margin-top: 4px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def init_session() -> None:
    if "conversation_id" not in st.session_state:
        st.session_state.conversation_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "active_skill" not in st.session_state:
        st.session_state.active_skill = None
    if "token_usage" not in st.session_state:
        st.session_state.token_usage = {}
    if "skill_sessions" not in st.session_state:
        st.session_state.skill_sessions = []


def fetch_skills() -> list[dict]:
    try:
        r = httpx.get(f"{BACKEND_URL}/api/v1/skills", timeout=5.0)
        return r.json()
    except Exception:
        return []


def send_message(message: str, force_skill: str | None = None) -> dict | None:
    """Send message and collect full SSE stream. Returns final_response event."""
    payload = {
        "conversation_id": st.session_state.conversation_id,
        "message": message,
        "force_skill": force_skill,
    }
    final = None
    try:
        with httpx.Client(timeout=120.0) as client:
            with client.stream(
                "POST", f"{BACKEND_URL}/api/v1/chat", json=payload
            ) as r:
                for line in r.iter_lines():
                    if line.startswith("data: ") and not line.endswith("[DONE]"):
                        data = json.loads(line[6:])
                        if data.get("event") == "final_response":
                            final = data
    except Exception as e:
        st.error(f"Connection error: {e}")
    return final


init_session()
skills = fetch_skills()
skill_map = {s["skill_id"]: s for s in skills}

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center;padding:16px 0 8px">
            <div style="font-size:40px">🤖</div>
            <div style="font-size:18px;font-weight:700;margin-top:4px">Multi-Skill Agent</div>
            <div style="font-size:11px;color:#888;margin-top:2px">Powered by LangGraph</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f'<div style="font-size:11px;color:#aaa;text-align:center;margin-bottom:12px">'
        f"Thread: <code>{st.session_state.conversation_id[:8]}...</code></div>",
        unsafe_allow_html=True,
    )

    if st.button("🔄 New Conversation", use_container_width=True):
        st.session_state.conversation_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.session_state.active_skill = None
        st.session_state.token_usage = {}
        st.session_state.skill_sessions = []
        st.rerun()

    st.divider()

    # Active skill badge
    st.markdown("**Active Skill**")
    if st.session_state.active_skill:
        skill_id = st.session_state.active_skill
        icon = SKILL_ICONS.get(skill_id, "🤖")
        name = skill_map.get(skill_id, {}).get("display_name", skill_id)
        color = SKILL_COLORS.get(skill_id, "#888")
        st.markdown(
            f'<div style="background:{color}22;border:1px solid {color}55;'
            f"border-left:4px solid {color};padding:10px 14px;border-radius:8px;"
            f'margin-bottom:8px">'
            f'<span style="font-size:20px">{icon}</span> '
            f'<span style="font-weight:600;font-size:14px">{name}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div style="background:#f5f5f5;border:1px solid #ddd;'
            "border-radius:8px;padding:10px 14px;color:#888;font-size:13px\">"
            "No active skill — send a message</div>",
            unsafe_allow_html=True,
        )

    st.divider()

    # Manual skill override
    st.markdown("**Force Skill Override**")
    skill_options = ["🤖 Auto (router decides)"] + [
        f"{s['icon']} {s['display_name']}" for s in skills
    ]
    override = st.selectbox(
        "Select skill", skill_options, key="skill_override", label_visibility="collapsed"
    )
    forced_skill_id = None
    if override != "🤖 Auto (router decides)":
        idx = skill_options.index(override) - 1
        if 0 <= idx < len(skills):
            forced_skill_id = skills[idx]["skill_id"]

    st.divider()

    # Token usage breakdown
    st.markdown("**Token Usage This Session**")
    total_tokens = sum(st.session_state.token_usage.values())
    st.metric("Total Tokens", f"{total_tokens:,}")
    for sk_id, tokens in st.session_state.token_usage.items():
        icon = SKILL_ICONS.get(sk_id, "🤖")
        name = skill_map.get(sk_id, {}).get("display_name", sk_id)
        color = SKILL_COLORS.get(sk_id, "#888")
        pct = int(tokens / max(total_tokens, 1) * 100)
        st.markdown(
            f'<div style="margin:4px 0">'
            f'<span style="color:{color}">{icon}</span> {name}: '
            f'<b>{tokens:,}</b> ({pct}%)'
            f"</div>",
            unsafe_allow_html=True,
        )

    st.divider()

    # Skill sessions panel
    with st.expander("📋 Skill Sessions", expanded=False):
        if not st.session_state.skill_sessions:
            st.caption("No sessions yet.")
        for session in st.session_state.skill_sessions:
            sk_id = session.get("skill_id", "")
            icon = SKILL_ICONS.get(sk_id, "🤖")
            name = skill_map.get(sk_id, {}).get("display_name", sk_id)
            color = SKILL_COLORS.get(sk_id, "#888")
            st.markdown(
                f'<div style="border-left:3px solid {color};padding:6px 10px;'
                f'margin:4px 0;border-radius:4px">'
                f'<b>{icon} {name}</b><br/>'
                f'<span style="font-size:11px;color:#888">'
                f"Turns: {session.get('turn_count', 0)}</span></div>",
                unsafe_allow_html=True,
            )
            if session.get("handoff_summary"):
                st.caption(f"↳ {session['handoff_summary'][:120]}...")

    # Available skills panel
    with st.expander("🧠 Available Skills", expanded=False):
        for s in skills:
            sk_id = s["skill_id"]
            color = SKILL_COLORS.get(sk_id, "#888")
            st.markdown(
                f'<div style="border-left:3px solid {color};padding:6px 10px;'
                f'margin:4px 0;border-radius:4px">'
                f'<b>{s["icon"]} {s["display_name"]}</b><br/>'
                f'<span style="font-size:11px;color:#888">max {s["max_turns"]} turns | '
                f'{s["output_format"]}</span></div>',
                unsafe_allow_html=True,
            )

# ── Main chat area ────────────────────────────────────────────────────────────
st.markdown(
    """
    <div style="padding:8px 0 24px">
        <h1 style="font-size:28px;font-weight:700;margin:0">
            Eerly Multi-Skill Agent
        </h1>
        <p style="color:#888;margin:4px 0 0;font-size:14px">
            Ask anything — the agent dynamically switches between skills based on your intent.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Render conversation history
for msg in st.session_state.messages:
    role = msg["role"]
    content = msg["content"]
    sk_id = msg.get("skill_id")
    output_format = msg.get("output_format", "MARKDOWN")

    with st.chat_message(role):
        if sk_id and role == "assistant":
            color = SKILL_COLORS.get(sk_id, "#888")
            icon = SKILL_ICONS.get(sk_id, "🤖")
            name = skill_map.get(sk_id, {}).get("display_name", sk_id)
            st.markdown(
                f'<span class="skill-badge" style="background:{color}22;'
                f'color:{color};border:1px solid {color}55">'
                f"{icon} {name}</span>",
                unsafe_allow_html=True,
            )

        if output_format == "STRUCTURED":
            try:
                st.json(json.loads(content))
            except Exception:
                st.code(content, language="json")
        elif output_format == "MARKDOWN":
            st.markdown(content)
        else:
            st.write(content)

# Chat input
if prompt := st.chat_input("Ask anything — the agent will pick the right skill..."):
    # Show user message immediately
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    # Call backend and show spinner
    with st.chat_message("assistant"):
        with st.spinner(f"{'🔍 ' + forced_skill_id if forced_skill_id else '🤖 Routing...'} Thinking..."):
            result = send_message(prompt, force_skill=forced_skill_id)

    if result:
        sk_id = result.get("active_skill", "")
        response_text = result.get("response", "")
        tokens = result.get("tokens_used", 0)
        output_format = result.get("output_format", "MARKDOWN")

        # Update session state
        st.session_state.active_skill = sk_id
        st.session_state.token_usage[sk_id] = (
            st.session_state.token_usage.get(sk_id, 0) + tokens
        )
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": response_text,
                "skill_id": sk_id,
                "output_format": output_format,
            }
        )

        # Refresh skill sessions from backend
        try:
            r = httpx.get(
                f"{BACKEND_URL}/api/v1/conversations/{st.session_state.conversation_id}/skill-sessions",
                timeout=5.0,
            )
            if r.status_code == 200:
                st.session_state.skill_sessions = r.json()
        except Exception:
            pass

        st.rerun()
