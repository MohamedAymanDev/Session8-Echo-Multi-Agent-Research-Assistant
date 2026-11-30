# Multi-Agent Research Assistant

An educational multi-agent system: type a topic and get a structured research report.
Built with **LangGraph**, **LangChain + Groq**, **Tavily Search** and **Streamlit**.

## Architecture

One **Supervisor** controls three **Worker** agents through a shared state.

```
                 ┌────────────┐
   topic ──────▶ │ Supervisor │ ──────▶ final report
                 └─────┬──────┘
        ┌──────────────┼───────────────┐
        ▼              ▼               ▼
  Research Agent  Analysis Agent  Writer Agent
  (Tavily + LLM)      (LLM)          (LLM)
```

| Agent | Job |
|---|---|
| Supervisor | Reads the shared state, decides which worker runs next, stops when done |
| Research Agent | Searches the web with Tavily and summarizes the findings |
| Analysis Agent | Finds insights, advantages, disadvantages and challenges |
| Writer Agent | Writes the report: Introduction, Main Findings, Analysis, Conclusion |

Workflow: `START → Supervisor → Research → Supervisor → Analysis → Supervisor → Writer → Supervisor → END`

## Project structure

| File | Purpose |
|---|---|
| `config.py` | Loads `.env`, checks API keys, creates the Groq LLM |
| `agents.py` | The 4 agents as simple functions |
| `workflow.py` | Shared state + LangGraph `StateGraph` |
| `app.py` | Streamlit interface |
| `requirements.txt` | Dependencies |
| `.env.example` | Template for your API keys |

## Setup (Windows PowerShell)

```powershell
cd multi_agent_research

# 1. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your .env file, then open it and paste your API keys
Copy-Item .env.example .env
notepad .env
```

If PowerShell blocks the activation script, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Get free API keys from [Groq Console](https://console.groq.com/keys) and [Tavily](https://app.tavily.com/).

## Run

```powershell
streamlit run app.py
```

Open http://localhost:8501, enter a topic such as *The Future of Artificial Intelligence*, and click **Generate Report**.

## Swarm Version (`Swarm_Agents/`)

The same research assistant is also built with the **Swarm** architecture (`langgraph-swarm`).
There is **no supervisor**: the three agents hand control directly to each other, and each agent
decides by itself when to answer and when to hand off. A handoff is a tool named `transfer_to_<agent>`.

```
user ──▶ research_agent ──▶ analysis_agent ──▶ writer_agent ──▶ final report
               ▲                                      │
               └──────── (only for a NEW topic) ──────┘
```

| Agent | Tools | Hands off to |
|---|---|---|
| `research_agent` | `search_web` (Tavily) | `analysis_agent` |
| `analysis_agent` | - | `writer_agent` |
| `writer_agent` | - | `research_agent` (new topic only) |

How it works:

- All agents share **one message history**, so the research reaches the analyst and the writer.
- The swarm remembers the **active agent** with a checkpointer (`InMemorySaver`), so a follow-up message such as *"make it shorter"* goes straight to the Writer.
- `recursion_limit=25` stops agents from passing the task back and forth forever.

The Swarm folder sits next to this one and has the same simple structure:

| File | Purpose |
|---|---|
| `Swarm_Agents/config.py` | Loads `.env`, checks API keys, creates the Groq LLM |
| `Swarm_Agents/agents.py` | Tavily tool + the 3 swarm agents and their handoff tools |
| `Swarm_Agents/workflow.py` | `create_swarm(...)` with a checkpointer |
| `Swarm_Agents/app.py` | Streamlit interface with live progress |
| `Swarm_Agents/swarm.py` | Standalone single-file version (whole swarm + terminal runner) |
| `Swarm_Agents/requirements.txt` | Dependencies |
| `Swarm_Agents/.env.example` | Template for your API keys |

Run it (Windows PowerShell):

```powershell
cd ..\Swarm_Agents
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
streamlit run app.py
```

Or run the single-file version from the terminal: `python swarm.py`

### Supervisor vs Swarm

| | Supervisor version | Swarm version |
|---|---|---|
| Who decides the next step? | One central supervisor | Each agent |
| Order of work | Fixed by Python code | Chosen by the agents' LLM |
| After a worker finishes | Returns to the supervisor | Conversation stays with that agent |
| LLM calls | More | Fewer |
| Predictability | High | Lower (a model may skip a handoff) |
| Best for | Pipelines that must be controlled | Conversations with specialists |

## Error handling

Each worker wraps its work in `try/except`. On failure it writes an `error` message to the shared state; the Supervisor then stops the workflow and the UI shows the error. Missing API keys are detected before any agent runs.

## Ideas to extend

- Let the Supervisor use an LLM to choose the next worker.
- Add a review loop where the Supervisor sends the report back for improvement.
- In the Swarm version, add a `reason` argument to the handoff so each agent writes a short briefing for the next one.