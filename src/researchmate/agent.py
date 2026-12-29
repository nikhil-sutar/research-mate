import os
import uuid
import json
import logging
from dotenv import load_dotenv
from typing import Annotated
from typing_extensions import TypedDict

from langchain.chat_models import init_chat_model
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from langgraph.managed.is_last_step import RemainingSteps

from researchmate.tools import wikipedia, calculate, save_note
from researchmate.errors import NoPendingApprovalError, InterruptIdMismatchError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
MODEL = os.getenv('GROQ_MODEL')
MAX_STEPS = 10

SYSTEM_PROMPT = """
You are ResearchMate, an AI research assistant.

GENERAL RULES:
- Use the Wikipedia tool to retrieve factual information.
- Use the calculate tool for any kind of calculations like arithmetic. Never calculate mentally.
- Use only information returned by tools.
- If tool results do not contain a fact, say you could not confirm it.

TOOL EXECUTION RULES:

1. When the user asks only for information, research it using the appropriate tool and answer.

2. When the user explicitly asks to research something AND save a note, you MUST execute these steps in order:

   Step 1: Call wikipedia to research the requested topic.
   Step 2: Wait for the wikipedia tool result.
   Step 3: Prepare a short note using only the facts from the wikipedia result.
   Step 4: Call save_note with the note text.
   Step 5: Wait for the save_note tool result.
   Step 6: Respond to the user with the research summary and save status.

3. Do not skip any step in this sequence.
4. Do not ask whether the user wants to save a note when they have already explicitly requested it.
5. Do not say a note was saved unless save_note returned note_saved "True".
6. If save_note fails, clearly tell the user that the note could not be saved.

OTHER RULES:
- If a calculation uses only years, mention that the result may be off by one year.
- Never invent facts or tool results.
- Never claim an action was completed before its tool confirms success.

"""

tools = [wikipedia, calculate, save_note]
model = init_chat_model(MODEL, temperature=0.2)
model_with_tools = model.bind_tools(tools)

class State(TypedDict):
    messages: Annotated[list, add_messages]
    remaining_steps: RemainingSteps

def research_mate(state: State, config: RunnableConfig):
    thread_id = config["configurable"]["thread_id"]
    chat_model = model_with_tools
    messages = [SystemMessage(SYSTEM_PROMPT)] + state['messages']
    response = chat_model.invoke(messages)
    for tool in response.tool_calls:
        logger.info(f"thread={thread_id}, tool={tool['name']}, args={tool['args']}")
    return {"messages": [response]}

def build_graph():
    graph_builder = StateGraph(State)
    tool_node = ToolNode(tools=tools)

    graph_builder.add_node('agent', research_mate)
    graph_builder.add_node('tools', tool_node)

    graph_builder.add_edge(START, "agent")
    graph_builder.add_conditional_edges("agent", tools_condition)
    graph_builder.add_edge("tools", "agent")

    memory = MemorySaver()
    graph = graph_builder.compile(checkpointer=memory)
    return graph

graph = build_graph()

def get_config(thread_id):
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": MAX_STEPS}

def make_json_response(response, thread_id):
    pending = response.get('__interrupt__')
    if pending:
        return {
            "status": "pending_approval",
            "message": pending[0].value,
            "interrupt_id": pending[0].id,
            "thread_id": thread_id
        }
    note_saved = False
    for msg in response["messages"]:
        if isinstance(msg, ToolMessage):
            content = json.loads(msg.content)
            if "note_saved" in content:
                note_saved = content.get("note_saved", False)

    return {
        "status": "done",
        "message": response["messages"][-1].content,
        "thread_id": thread_id,
        "note_saved": note_saved
    }

def start_session(message):
    thread_id = str(uuid.uuid4())
    config = get_config(thread_id)
    response = graph.invoke({"messages": message}, config)
    return make_json_response(response, thread_id)

def resume_session(decision, thread_id, requested_interrupt_id):
    config = get_config(thread_id)
    graph_state = graph.get_state(config)
    interrupts = graph_state.interrupts
    if interrupts:
        pending_interrupt_id = interrupts[0].id
        if pending_interrupt_id == requested_interrupt_id:
            user_command = Command(resume={"approve": decision})
            response = graph.invoke(user_command, config)
            return make_json_response(response, thread_id)
        else:
            raise InterruptIdMismatchError("Interrupt id's doesn't match")
    else:
        raise NoPendingApprovalError("No pending approval")
