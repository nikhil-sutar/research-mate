import logging
import requests
import ast
import operator
from langchain_core.tools import tool
from langgraph.types import interrupt

logger = logging.getLogger(__name__)

NOTES_FILE = "notes.txt"

ALLOWED_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv
}

def eval_node(node):
    # Case 1: plain number
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Only numbers are allowed")

    # Case 2: Binary operation
    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in ALLOWED_OPERATORS: 
            raise ValueError("Operation not allowed")

        left = eval_node(node.left)
        right = eval_node(node.right)

        return ALLOWED_OPERATORS[op_type](left, right)

    # Case 3: Unary operators
    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in ALLOWED_OPERATORS:
            raise ValueError("Operation not allowed")
        value = eval_node(node.operand)
        return ALLOWED_OPERATORS[op_type](value)

    raise ValueError("Expression not allowed")

@tool
def wikipedia(topic: str) -> dict:
    """Retrieve an introductory wikipedia summary for a topic."""
    if not isinstance(topic, str) or not topic.strip():
        return {"error": "topic must be non-empty string", "retryable": False}
    try:
        response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "titles":topic,
                "format": "json",
                "redirects": 1
            },
            headers={"User-Agent": "ResearchMateLearningBot/0.1 (educational project)"},
            timeout=10
        )
        response.raise_for_status()
        pages = response.json()['query']['pages']
        page = next(iter(pages.values()))
        if "missing" in page:
            return {
                "error": "No wikipedia article with this exact topic",
                "retryable": False
            }
        return {'topic': topic, 'Summary':page.get("extract","No Summary found")}
    except requests.exceptions.ConnectTimeout:
        return {"error": "The request timed out while trying to connect to the remote server.", "retryable":True}
    except Exception as e:
        logger.error("Something went wrong", exc_info=e)
        return {"error": "Something went wrong!"}
@tool
def calculate(expression: str):
    """
        Calculate an arithmatic expression. Use this for ANY calculation, 
        even simple subtraction. Do not calculate in your head. 
        Allowed: numbers, + - * / and parentheses. No words, units or variables.
    """
    try:
        if not isinstance(expression, str):
            return {"error": "expression must be a non-empty string", "retryable": False}
        else:
            tree = ast.parse(expression, mode="eval")
            result = eval_node(tree.body)
            return {"expression": expression, "result": result}
    except ZeroDivisionError:
        return {"error": "Division by zero", "retryable": False}
    except (ValueError, SyntaxError):
        return {"error": "Invalid expression. Use only numbers, + - * / and parentheses", "retryable": False}

@tool
def save_note(note: str):
    """ 
        Save a short note to a notes file. Use ONLY when user asks to save a note. 
        The user must approve before anything is saved.
    """

    if not isinstance(note, str) or not note.strip():
        return {"error": "note must be non-empty string", "retryable": False}
    if len(note) > 2000:
        return {"error": "note is too long (max characters 2000)", "retryable": False}
    
    response = interrupt(f"Do you want to save below note: \n {note}")
    if response["approve"]:
        with open(NOTES_FILE, "a", encoding='utf-8') as file:
            file.write(note.strip() + "\n\n")
        return {"note_saved": True, "file": NOTES_FILE}
    else:
        return {"error": "User declined. Do not retry. Tell the user the note was not saved.", "retryable": False}