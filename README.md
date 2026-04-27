# Eerly Multi-Skill Agent

> **Eerly.AI Technical Assessment — Problem 2: Single Agent, Multi-Skill Node**

A production-grade LangGraph-based conversational AI agent that dynamically switches between four skill personas through a **single `agent_node`**, with per-skill isolated state, PostgreSQL persistence, a FastAPI backend, and a Streamlit frontend.

## 🎥 Demo Video
Watch the agent seamlessly switch skills and maintain isolated states:

[![Eerly Multi-Skill Agent Demo](https://img.youtube.com/vi/iS36bYcYXkU/0.jpg)](https://youtu.be/iS36bYcYXkU)

---

## Architecture Overview

```text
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

### 2. Why `skill_states` uses a dict namespace?

```python
skill_states: dict[str, dict]
# e.g. skill_states["research_analyst"] = {"research_topic": "...", ...}
#      skill_states["writing_coach"]    = {"original_text": "...", ...}
```

Each skill writes ONLY to its own key. The `agent_node` extracts `skill_states.get(active_skill, {})` and passes **only that** to the LLM. When you switch from Research Analyst to Writing Coach, the research analyst's sources and claims are stored but invisible — and vice versa.

### 3. Advanced Context Engineering

- **Token Budget Manager**: Dynamically tracks context lengths (reserving space for system prompts and tool outputs).
- **History Compression**: Trims or summarizes oldest messages when context limit is approached.
- **Handoff Summaries**: Summarizes the previous skill's state and injects it into the new skill when switching contexts.
- **Robust Tool Handlers**: Wraps Groq LLM calls to catch server-side tool validation errors (e.g., model hallucinating `web_browser.open`) and seamlessly triggers a text-fallback.

---

## Project Structure

The project is split into a modular backend service and a lightweight frontend application. Both utilize `uv` for lightning-fast dependency resolution.

```text
eerly-multiskill-agent/
├── .env.example             # Environment templates
├── backend/                 # FastAPI & LangGraph service
│   ├── pyproject.toml       # Backend dependencies
│   ├── alembic.ini          # Migration config
│   ├── main.py              # FastAPI application entry point
│   ├── alembic/             # Database migrations
│   └── app/                 
│       ├── config/          # Central DB URL generation & Engine
│       ├── models/          # SQLAlchemy ORM models
│       ├── schemas/         # Pydantic schemas for the API
│       ├── api/v1/          # RESTful routing layers
│       ├── services/        # Central LLM Factory, Token Budget
│       └── agent/           # LangGraph Implementation
│           ├── graph.py     # Main graph construction
│           ├── state.py     # AgentState definition
│           ├── nodes/       # Agent logic and tools execution
│           ├── skills/      # Skill definitions
│           └── tools/       # Tool implementations
├── frontend/                # Streamlit UI
│   ├── pyproject.toml       # Frontend dependencies
│   └── app.py               # Application entry point
└── tests/                   # Pytest suite
```

---

## Local Setup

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
Edit the `.env` file and fill out your granular database credentials (`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`), your `GROQ_API_KEY`, and `TAVILY_API_KEY`.

### 3. Install Backend Dependencies
```bash
cd backend
# Create a virtual environment and activate it
uv venv
# Windows: .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate

# Install all backend dependencies
uv sync
```

### 4. Install Frontend Dependencies
Open a second terminal:
```bash
cd frontend
# Create a virtual environment and activate it
uv venv
# Windows: .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate

# Install all frontend dependencies
uv sync
```

### 5. Database Migrations
In the backend terminal (with backend `.venv` activated):
```bash
alembic upgrade head
```

### 6. Start Servers

**Start FastAPI Backend:**
In the backend terminal:
```bash
uv run main.py
# Server runs on http://localhost:8000
```

**Start Streamlit Frontend:**
In the frontend terminal (with frontend `.venv` activated):
```bash
uv run streamlit run app.py --server.port 8501
# App runs on http://localhost:8501
```

---

## Environment Variables

| Variable | Description | Example / Default |
|---|---|---|
| `DB_USER` | Database user | `avnadmin` |
| `DB_PASSWORD` | Database password | `YOUR_DB_PASSWORD` |
| `DB_HOST` | Database host | `pg-something.aivencloud.com` |
| `DB_PORT` | Database port | `26430` |
| `DB_NAME` | Database name | `defaultdb` |
| `LLM_PROVIDER` | Provider configuration | `groq` |
| `LLM_MODEL` | Main agent model | `llama-3.3-70b-versatile` |
| `ROUTER_MODEL` | Fast model for skill router | `llama-3.1-8b-instant` |
| `GROQ_API_KEY` | Groq API Key | `gsk_...` |
| `TAVILY_API_KEY` | Tavily web search API key | `tvly-...` |

---

## Running Tests
Tests are located in the `tests/` directory and use `pytest`.
```bash
cd backend
uv run python -m pytest ../tests/unit/
```