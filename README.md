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

The system relies on actual exact tokens returned by the LLM metadata to efficiently manage token tracking, dynamically retaining the last 20 conversational turns (`MAX_HISTORY_TURNS`).

---

## Local Setup

The project uses `uv` for lightning-fast dependency management inside a unified monorepo.

### 1. Prerequisites
- Python 3.11+
- Install `uv`: `pip install uv`
- Running PostgreSQL instance (Aiven, Supabase, or Local)

### 2. Clone and Configure
```bash
git clone <repo-url>
cd eerly-multiskill-agent

# Create and configure the environment variables
cp .env.example .env
```
Edit the `.env` file and fill out your granular database credentials (`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`), your `GROQ_API_KEY` / `OPENAI_API_KEY`, and `TAVILY_API_KEY`.

### 3. Install Dependencies
```bash
# This creates a single virtual environment (.venv) at the root and installs the package via hatchling.
uv venv
.venv\Scripts\activate          # Windows
# or: source .venv/bin/activate  # macOS/Linux

uv sync
```

### 4. Database Migrations
```bash
# Run alembic migrations to create tables
cd backend
alembic upgrade head
```

### 5. Start Servers

**Start FastAPI Backend:**
```bash
cd backend
uv run .\main.py
# Server runs on http://localhost:8000
```

**Start Streamlit Frontend (In a separate terminal):**
```bash
# Don't forget to activate the venv
.venv\Scripts\activate
cd frontend
streamlit run app.py
# App runs on http://localhost:8501
```

---

## Docker Setup (Alternative)

A unified Dockerfile is included at the root level which serves both the frontend and backend.
```bash
docker-compose up --build
```
- **Backend**: `http://localhost:8000`
- **Frontend**: `http://localhost:8501`

---

## Environment Variables

| Variable | Description | Example / Default |
|---|---|---|
| `DB_USER` | Database user | `avnadmin` |
| `DB_PASSWORD` | Database password | `YOUR_DB_PASSWORD` |
| `DB_HOST` | Database host | `pg-something.aivencloud.com` |
| `DB_PORT` | Database port | `26430` |
| `DB_NAME` | Database name | `defaultdb` |
| `LLM_PROVIDER` | `groq`, `openai`, or `gemini` | `groq` |
| `LLM_MODEL` | Main agent model | `openai/gpt-oss-120b` |
| `ROUTER_MODEL` | Fast model for skill router | `openai/gpt-oss-120b` |
| `GROQ_API_KEY` | Groq API Key | `gsk_...` |
| `OPENAI_API_KEY` | OpenAI API Key (if using OpenAI) | `sk-...` |
| `GOOGLE_API_KEY` | Gemini API Key (if using Gemini) | `AIza...` |
| `TAVILY_API_KEY` | Tavily web search API key | `tvly-...` |
| `BACKEND_URL` | Backend URL for frontend | `http://localhost:8000` |

---

## API Documentation and Payload Examples

The backend provides a RESTful API built on FastAPI.

### 1. Chat Endpoint (SSE Stream)
**`POST /api/v1/chat`**
Accepts a chat message and streams the AI's response using Server-Sent Events (SSE).

**Request Payload:**
```json
{
  "message": "Please review this python code: print('hello')",
  "conversation_id": "optional-uuid-here",
  "force_skill": null
}
```

**Response Stream:**
```text
data: {"event": "start", "conversation_id": "b3e34e56-1234..."}

data: {"event": "node_update", "node": "skill_router"}

data: {"event": "node_update", "node": "agent_node"}

data: {"event": "node_update", "node": "skill_finaliser"}

data: {"event": "final_response", "conversation_id": "b3e34e56-1234...", "response": "This code looks good but lacks a main guard...", "active_skill": "code_reviewer", "skill_switched": false, "previous_skill": null, "tokens_used": 245, "output_format": "MARKDOWN"}

data: [DONE]
```

### 2. List Skills
**`GET /api/v1/skills`**
Returns a list of all dynamically loaded skills.

**Response:**
```json
[
  {
    "skill_id": "research_analyst",
    "display_name": "Research Analyst",
    "icon": "🔬",
    "max_turns": 15,
    "output_format": "MARKDOWN"
  },
  {
    "skill_id": "code_reviewer",
    "display_name": "Code Reviewer",
    "icon": "🔍",
    "max_turns": 20,
    "output_format": "MARKDOWN"
  }
]
```

### 3. Force Activate Skill
**`POST /api/v1/skills/{skill_id}/activate`**
Forces a specific skill session to open for a conversation, overriding the automatic intent router.

**Request:** `POST /api/v1/skills/sql_assistant/activate?conversation_id=abc` (Empty Body)

**Response:**
```json
{
  "status": "success",
  "message": "Skill 'sql_assistant' force-activated for conversation 'abc'",
  "skill_id": "sql_assistant",
  "conversation_id": "abc"
}
```

### 4. Conversation Metadata
**`GET /api/v1/conversations/{conversation_id}`**

**Response:**
```json
{
  "conversation_id": "abc-123",
  "total_turns": 5,
  "active_skill": "sql_assistant",
  "skill_switch_count": 2,
  "token_usage_total": 4500
}
```

### 5. Skill Session History
**`GET /api/v1/conversations/{conversation_id}/skill-sessions`**
Returns the history of when each skill was active, and its final handoff summary.

**Response:**
```json
[
  {
    "skill_id": "writing_coach",
    "started_at": "2024-05-14 10:00:00.000000+00:00",
    "ended_at": "2024-05-14 10:05:00.000000+00:00",
    "turn_count": 3,
    "handoff_summary": "Edited a poem about stars."
  }
]
```

### 6. Health Check
**`GET /api/v1/health`**
Verifies database, LLM provider, and tool connections.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "llm_provider": "groq",
  "llm_model": "openai/gpt-oss-120b",
  "tavily_api": "configured"
}
```

---

## Project Structure

```
eerly-multiskill-agent/
├── pyproject.toml           # Unified monorepo build configs (uv & hatchling)
├── docker-compose.yml       # Composed frontend & backend setup
├── Dockerfile               # Unified container configuration
├── .env.example             # Environment templates
├── backend/
│   ├── alembic.ini          # Migration config
│   ├── main.py              # FastAPI application entry point
│   ├── alembic/             # Database migrations
│   └── app/
│       ├── config/          # Central DB URL generation & Engine
│       ├── models/          # SQLAlchemy ORM models
│       ├── schemas/         # Pydantic schemas for the API
│       ├── api/v1/          # RESTful routing layers
│       ├── services/        # Central LLM Factory, Token Budget
│       └── agent/
│           ├── graph.py     # LangGraph structure
│           ├── state.py     # AgentState definition
│           ├── nodes/       # Agent logic and tools execution
│           ├── skills/      # Skill definitions
│           └── tools/       # Tool implementations (Tavily, HTTP, etc)
├── frontend/
│   └── app.py               # Streamlit application
└── tests/
    └── ...                  # Integration and Unit tests
```
