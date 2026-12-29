# ResearchMate

A small research agent built with **LangGraph** and **FastAPI**.
It looks up facts on Wikipedia, does safe calculations, and saves notes to a file **only after the user approves**.

## What it does

| Tool | Purpose |
|---|---|
| `wikipedia` | Get an intro summary for a topic |
| `calculate` | Safe arithmetic (`+ - * /`, parentheses). Uses `ast`, never `eval` |
| `save_note` | Append a note to `notes.txt`. Pauses for human approval first |

## How approval works

1. `POST /chat` runs the agent.
2. If the model wants to save a note, the graph **pauses** (`interrupt`) and the API returns `pending_approval` with a `thread_id` and an `interrupt_id`.
3. `POST /approve/{thread_id}` sends the user's decision. The graph resumes.
4. The file is written only in code, after `approved: true`. The prompt cannot bypass this.

The `interrupt_id` must match the pending one. This stops an old or wrong approval from being applied.

## Project structure

```
src/researchmate/
  main.py      # FastAPI endpoints
  agent.py     # LangGraph graph, state, start/resume logic
  tools.py     # the three tools
  schemas.py   # request/response models
  errors.py    # custom errors + FastAPI exception handlers
pyproject.toml # dependencies (managed with uv)
uv.lock
.env.example
```

## Setup

```bash
git clone https://github.com/nikhil-sutar/research-mate.git
cd research-mate
uv sync
cp .env.example .env             # then add your values
```

Needs [uv](https://docs.astral.sh/uv/).

`.env`:

```
GROQ_API_KEY=your_key_here
GROQ_MODEL=groq:openai/gpt-oss-120b
```

Run:

```bash
uv run uvicorn researchmate.main:app --reload --app-dir src
```

Open `http://127.0.0.1:8000/docs` to try the API.

## Example

```bash
# 1. Ask and save a note
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me about Alan Turing and save a short note"}'
# -> {"status": "pending_approval", "message": "Do you want to save ...",
#     "thread_id": "...", "interrupt_id": "..."}

# 2. Approve
curl -X POST http://127.0.0.1:8000/approve/<thread_id> \
  -H "Content-Type: application/json" \
  -d '{"approved": true, "interrupt_id": "<interrupt_id>"}'
# -> {"status": "done", "message": "...", "note_saved": true}
```

`note_saved` is set from the tool result in code, not from the model's text.

## Errors

| Case | HTTP code |
|---|---|
| No pending approval for this thread | 404 |
| `interrupt_id` does not match | 400 |
| Step limit reached (`MAX_STEPS = 10` per call) | 500 |
| Any other error | 500 (details only in logs) |

Error body: `{"status": "error", "message": "..."}`

## Safety choices

- Approval is enforced in code, not in the prompt.
- Notes go to a fixed file. The model cannot choose a path.
- Step limit stops runaway loops. It applies to each API call.
- Tool errors return as data (`error`, `retryable`) so the model can react.
- Logs show which tools the model requested, with the `thread_id`.

## Manual loop vs LangGraph

I first built this with a hand-written agent loop and my own store for pending approvals. That version is kept in the [`manual-version` branch](https://github.com/nikhil-sutar/research-mate/tree/manual-version). In the LangGraph version, the framework handles the loop, tool execution, state, and pause/resume. I still had to design the tools, the prompt, the approval check, and the error handling myself.

## Limits

- State is kept in memory (`MemorySaver`). It is lost on restart and not shared between workers. A SQLite or Redis checkpointer would fix this.
- No authentication.
- Wikipedia lookup needs an exact title.

## Next steps

- Persistent checkpointer
- Auth
- Tests