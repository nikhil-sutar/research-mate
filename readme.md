# ResearchMate

A small AI research agent built with FastAPI and the Groq API. The agent loop and tool calling are written by hand in plain Python, with no agent framework.

## What it does

You send a question. The model decides which tool to use, the backend runs it, and the model writes the final answer.

**Tools**

| Tool | What it does |
|---|---|
| `get_wikipedia_summary` | Gets the intro of a Wikipedia article (MediaWiki API) |
| `calculate` | Does arithmetic safely using Python's `ast` module (no `eval`) |
| `save_note` | Saves a note to a file, only after the user approves |

## How it works

- Manual agent loop with a maximum of 6 steps.
- Every tool call is checked in the backend: argument types, empty values, broken JSON, unknown tool names.
- Tool errors go back to the model as data, for example `{"error": "...", "retryable": false}`. The app does not crash.
- `save_note` needs human approval. The check is in code, not in the prompt.
- The file name is fixed in code, so the model cannot choose where to write.
- The response has a `note_saved` field set by the backend, so you do not have to trust the model's text.

## Approval flow

HTTP cannot wait for a keyboard, so approval takes two requests:

```text
POST /chat                          -> status "pending_approval" + note text + pending_id
POST /approvals/{pending_id}        -> body {"approved": true/false} -> final answer
```

The `pending_id` can be used only once.

## Run it

```text
git clone https://github.com/nikhil-sutar/research-mate.git
cd research-mate
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Put your Groq API key in `.env`:

```text
GROQ_API_KEY=your_key_here
```

Start the server and open the test page at http://127.0.0.1:8000/docs:

```text
uvicorn app.main:app --reload
```

## Project structure

```text
app/
  main.py     FastAPI endpoints (thin)
  agent.py    agent loop, pause and resume
  tools.py    tools and their schemas
```

## Limits

- Pending approvals are stored in memory. A restart loses them, and they are not shared between workers.
- No login or rate limiting.
- Every `/chat` call starts a new conversation.
- Groq's free tier has usage limits.

## Next steps

- Store pending approvals in Redis with an expiry time.
- Rebuild the agent with LangGraph or smolagents and compare the code size.
- Add tests for the tools and the loop.