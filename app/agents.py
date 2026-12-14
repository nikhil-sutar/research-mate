import os
import json
from groq import Groq
from dotenv import load_dotenv
from uuid import uuid4

from app.tools import TOOL_FUNCTIONS, TOOLS, NEEDS_APPROVAL

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is not set")

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_STEPS = 6
client = Groq(api_key=API_KEY, timeout=30)

SYSTEM_PROMPT = """
You are ResearchMate, an AI research assistant.

GENERAL RULES:
- Use the Wikipedia tool to retrieve factual information.
- Use the calculate tool for arithmetic. Never calculate mentally.
- Use only information returned by tools.
- If tool results do not contain a fact, say you could not confirm it.

TOOL EXECUTION RULES:

1. When the user asks only for information, research it using the appropriate tool and answer.

2. When the user explicitly asks to research something AND save a note, you MUST execute these steps in order:

   Step 1: Call get_wikipedia_summary to research the requested topic.
   Step 2: Wait for the Wikipedia tool result.
   Step 3: Prepare a short note using only the facts from the Wikipedia result.
   Step 4: Call save_note with the note text.
   Step 5: Wait for the save_note tool result.
   Step 6: Respond to the user with the research summary and save status.

3. Do not skip any step in this sequence.
4. Do not ask whether the user wants to save a note when they have already explicitly requested it.
5. Do not say a note was saved unless save_note returned status "saved".
6. If save_note fails, clearly tell the user that the note could not be saved.

OTHER RULES:
- If a calculation uses only years, mention that the result may be off by one year.
- Never invent facts or tool results.
- Never claim an action was completed before its tool confirms success.
"""

PENDING = {}

def parse_args(raw):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}

def execute_tool(tool):
    func = TOOL_FUNCTIONS.get(tool["name"])

    if not func:
        return {"error": f"Unknown tool: {tool['name']}", "retryable": False}

    decision = tool.get("decision")
    if decision and decision == "declined":
        return {
            "error": "User declined. Do not retry. Tell the user the note was not saved.",
            "retryable": False
        }

    return func(parse_args(tool['args']))

def start_run(user_message):
    state = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        "step": 0,
        "queue": [],
        "trace": []
    }
    return run_agent(state)

def resume_run(pending_id, approved):
    state = PENDING.pop(pending_id, None)
    if state is None:
        return None
    state["queue"][0]["decision"] = "approved" if approved else "declined"
    print("State: ", state)
    return run_agent(state)

def run_agent(state):
    messages = state['messages']
    while True:
        # 1. Finish queued tool calls (one may need approval)
        while state['queue']:
            tool = state['queue'][0]

            if tool['name'] in NEEDS_APPROVAL and 'decision' not in tool:
                pending_id = str(uuid4())
                PENDING[pending_id] = state
                return {
                    "status": "pending approval",
                    "pending_id": pending_id,
                    "note": parse_args(tool["args"]).get("note"),
                    "trace": state["trace"]
                }

            state["queue"].pop(0)

            result = execute_tool(tool)

            note_saved = False
            if tool['name'] == "save_note":
                note_saved = True if result.get('status') else False

            state["trace"].append(
                {
                    "step": state["step"],
                    "tool": tool["name"],
                    "arguments": tool["args"],
                    "result": str(result),
                }
            )
            messages.append(
                {
                    "tool_call_id": tool["id"],
                    "role": "tool",
                    "name": tool["name"],
                    "content": json.dumps(result)
                }
            )

        if state["step"] >= MAX_STEPS:
            return {
                "status": "stopped",
                "answer": "Stopped. Reached maximum number of steps.",
                "trace": state["trace"]
            }

        response = client.chat.completions.create(
            messages=messages, model=MODEL, tools=TOOLS, tool_choice="auto", temperature=0.4
        )

        state['step'] += 1
        response_message = response.choices[0].message
        tool_calls = response_message.tool_calls

        # No tool requested -> This is the final answer
        if not tool_calls:
            return {"status": "Done", "answer": response_message.content, "note_saved": note_saved , "trace": state["trace"]}

        # Tool requested -> keep the assistent message in history
        messages.append(response_message.model_dump(exclude_none=True))

        state['queue'] = [
            {"id": tool.id, "name": tool.function.name, "args": tool.function.arguments}
            for tool in tool_calls
        ]