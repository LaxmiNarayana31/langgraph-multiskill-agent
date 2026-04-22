# Eerly Multi-Skill Agent

> **Eerly.AI Technical Assessment — Problem 2: Single Agent, Multi-Skill Node**

A production-grade LangGraph-based conversational AI agent that dynamically switches between four skill personas through a **single `agent_node`**, with per-skill isolated state, PostgreSQL persistence, a FastAPI backend, and a Streamlit frontend.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        LangGraph StateGraph                     │
│                                                                 │
│  START ──► skill_router ──► agent_node ──► skill_finaliser ──► END
│                                  │               ▲             │
│                                  ▼               │             │
│                            tool_executor ────────┘             │
│                                                                 │
│  Skills are DATA (not nodes), loaded dynamically:              │
│  ┌─────────────────┐  ┌──────────────────┐                    │
│  │ research_analyst│  │  writing_coach   │                    │
│  └─────────────────┘  └──────────────────┘                    │
│  ┌─────────────────┐  ┌──────────────────┐                    │
│  │  code_reviewer  │  │  sql_assistant   │                    │
│  └─────────────────┘  └──────────────────┘                    │
└─────────────────────────────────────────────────────────────────┘

┌──────────────────────┐         ┌──────────────────────┐
│   FastAPI Backend    │◄───────►│  Streamlit Frontend  │
│   :8000              │  HTTP   │  :8501               │
│                      │  SSE    │                      │
│  /api/v1/chat        │         │  Chat timeline       │
│  /api/v1/skills      │         │  Skill badge         │
│  /api/v1/health      │         │  Token counter       │
└──────────────────────┘         └──────────────────────┘
          │
          ▼
┌──────────────────────┐
│  PostgreSQL          │
│  - conversations     │
│  - skill_sessions    │
│  - LangGraph chkpt   │
└──────────────────────┘
```

---

## Key Design Decisions

### 1. Why ONE `agent_node`?

The entire skill system is built on the principle that **skills are data, not code paths**. Instead of routing to different LangGraph nodes (which would create brittle conditional graphs), the single `agent_node` dynamically loads the active `SkillDefinition` at runtime and:

- Injects the skill's `system_prompt` into the LLM call
- Binds only the skill's designated `tools`
- Reads only `skill_states[active_skill]` — never any other namespace

This means adding a new skill requires zero changes to the graph. It's a pure data operation.

### 2. Why `skill_states` uses a dict namespace?

```python
skill_states: dict[str, dict]
# e.g. skill_states["research_analyst"] = {"research_topic": "...", ...}
#      skill_states["writing_coach"]    = {"original_text": "...", ...}
```

Each skill writes ONLY to its own key. The `agent_node` extracts `skill_states.get(active_skill, {})` and passes **only that** to the LLM. When you switch from Research Analyst to Writing Coach, the research analyst's sources and claims are stored but invisible — and vice versa.

### 3. How the Token Budget Works

```
context_window_budget (16,000 tokens)
    ├── system_prompt tokens        (fixed per skill)
    ├── skill_state tokens          (variable, grows with session)
    ├── history_budget              (whatever's left)
    │       └── trimmed from oldest messages first
    └── response_reservation        (2,000 tokens, always reserved)
```

The `TokenBudgetManager` ensures the LLM never exceeds the context window by trimming the oldest conversation history first while always preserving the last 4 messages (2 turns).

---

## Local Setup (Docker — Recommended)

```bash
# 1. Clone and enter the project
git clone <repo-url>
cd eerly-multiskill-agent

# 2. Copy and fill the environment file
cp .env.example .env
# Edit .env with your API keys:
#   ANTHROPIC_API_KEY or OPENAI_API_KEY
#   TAVILY_API_KEY

# 3. Start all services
docker-compose up --build

# Services:
#   PostgreSQL → localhost:5432
#   Backend    → http://localhost:8000
#   Frontend   → http://localhost:8501
```

---

## Without Docker — Manual Setup

### Backend

```bash
cd backend

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# or: source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -e .

# Copy and configure env
cp ../.env.example ../.env
# Fill in ANTHROPIC_API_KEY, TAVILY_API_KEY, DATABASE_URL

# Run migrations (requires running PostgreSQL)
alembic upgrade head

# Start server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend

pip install -r requirements.txt
streamlit run app.py --server.port 8501
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Anthropic Claude API key | `""` |
| `OPENAI_API_KEY` | OpenAI API key (alternative) | `""` |
| `LLM_PROVIDER` | `anthropic` or `openai` | `anthropic` |
| `LLM_MODEL` | Model name | `claude-sonnet-4-20250514` |
| `POSTGRES_HOST` | PostgreSQL hostname | `localhost` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `POSTGRES_DB` | Database name | `eerly_agent` |
| `POSTGRES_USER` | Database user | `eerly` |
| `POSTGRES_PASSWORD` | Database password | `changeme` |
| `DATABASE_URL` | Full async DB URL | `postgresql+asyncpg://...` |
| `SYNC_DATABASE_URL` | Sync URL for Alembic/checkpointer | `postgresql://...` |
| `TAVILY_API_KEY` | Tavily web search API key | `""` |
| `LANGUAGETOOL_URL` | LanguageTool API endpoint | `https://api.languagetool.org/v2/check` |
| `BACKEND_URL` | Backend URL for frontend | `http://localhost:8000` |
| `SECRET_KEY` | App secret key | `change_this` |
| `HISTORY_COMPRESSION_THRESHOLD` | Tokens before history compression | `4000` |
| `MAX_HISTORY_TURNS` | Max turns to retain | `20` |
| `CONTEXT_WINDOW_BUDGET` | Total token budget per LLM call | `16000` |
| `RESPONSE_RESERVATION` | Tokens reserved for LLM response | `2000` |

---

## Running Tests

```bash
cd backend

# Unit tests only (no running backend required)
pytest tests/unit/ -v

# All tests (requires running backend + PostgreSQL)
pytest tests/ -v

# With coverage
pytest tests/unit/ -v --cov=app --cov-report=term-missing
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/chat` | Send message, receive SSE stream |
| `GET` | `/api/v1/skills` | List all registered skills |
| `POST` | `/api/v1/skills/{id}/activate` | Force-activate a skill |
| `POST` | `/api/v1/skills/reload` | Hot-reload skills from config |
| `GET` | `/api/v1/conversations/{id}` | Get conversation metadata |
| `GET` | `/api/v1/conversations/{id}/skill-sessions` | Get skill session history |
| `GET` | `/api/v1/health` | Health check (DB, LLM, Tavily) |

### Chat SSE Events

```
data: {"event": "start", "conversation_id": "..."}
data: {"event": "node_update", "node": "skill_router"}
data: {"event": "node_update", "node": "agent_node"}
data: {"event": "final_response", "response": "...", "active_skill": "...", ...}
data: [DONE]
```

---

## Demo Video

[Demo video link](https://loom.com/your-demo-link-here) ← Replace with your recording

---

## Skill Extension Guide

Adding a new skill takes **5 steps** — zero graph changes required:

### Step 1: Create the skill file

```python
# backend/app/agent/skills/my_new_skill.py
from app.agent.skills.base import SkillDefinition
from app.agent.tools.some_tool import some_tool

my_skill = SkillDefinition(
    skill_id="my_new_skill",
    display_name="My New Skill",
    icon="🚀",
    system_prompt="You are a ... Your rules: ...",
    tools=[some_tool],
    output_format="MARKDOWN",
    max_turns=20,
    private_state_schema={"key": None, "list_key": []},
    handoff_prompt="Summarise your session in 2-3 sentences.",
)
```

### Step 2: Create any needed tools

```python
# backend/app/agent/tools/some_tool.py
from langchain_core.tools import tool

@tool
async def some_tool(input: str) -> str:
    """Tool description for the LLM."""
    return f"Result: {input}"
```

### Step 3: Register in the registry

```python
# backend/app/agent/skills/registry.py
from app.agent.skills.my_new_skill import my_skill

# In _register_defaults():
self._skills[my_skill.skill_id] = my_skill
```

### Step 4: Add UI colours (optional)

```python
# frontend/app.py
SKILL_COLORS["my_new_skill"] = "#FF6B6B"
SKILL_ICONS["my_new_skill"] = "🚀"
```

### Step 5: Done!

The `skill_router` will automatically classify user intent and route to your new skill. The `agent_node` will dynamically load it. No graph changes needed.

---

## Project Structure

```
eerly-multiskill-agent/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/versions/001_initial.py
│   └── app/
│       ├── main.py          # FastAPI entry point
│       ├── config.py        # Settings
│       ├── database.py      # Async SQLAlchemy
│       ├── models.py        # ORM models
│       ├── schemas.py       # Pydantic schemas
│       ├── agent/
│       │   ├── graph.py     # LangGraph (1 agent_node!)
│       │   ├── state.py     # AgentState TypedDict
│       │   ├── nodes/       # 4 nodes total
│       │   ├── skills/      # Skills as data
│       │   └── tools/       # 8 tool implementations
│       └── services/
│           └── token_budget.py
├── frontend/
│   └── app.py               # Streamlit UI
└── tests/
    ├── unit/                # No DB required
    └── integration/         # Requires running backend
```
