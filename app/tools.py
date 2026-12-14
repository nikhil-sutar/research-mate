import os
import requests
import ast
import operator

NOTES_FILE = os.getenv("NOTES_FILE", "notes.txt")

ALLOWED_OPERATORS = {
    ast.UAdd : operator.pos,
    ast.USub : operator.neg,
    ast.Add : operator.add,
    ast.Sub : operator.sub,
    ast.Mult : operator.mul,
    ast.Div : operator.truediv
}

def get_wikipedia_summary(topic):
    try: 
        response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action":"query",
                "prop":"extracts",
                "exintro":1,
                "explaintext":1,
                "titles":topic,
                "format": "json",
                "redirects": 1
            },
            headers={"User-Agent": "ResearchMateLearningBot/0.1 (educational project)"},
            timeout=10
        )
        response.raise_for_status()
        pages = response.json()["query"]["pages"]
        page = next(iter(pages.values()))
        if "missing" in page:
            return {
                "error": "No wikipedia article with this exact topic",
                "retryable": False
            }
        return {'topic': topic, 'Summary':page.get("extract","No Summary found")}
    except requests.exceptions.ConnectTimeout:
        return {"error": "The request timed out while trying to connect to the remote server.", "retryable":True}

def eval_node(node):
    # Case 1: a plain number
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Only numbers are allowed")

    # Case 2: two sides and an operator
    if isinstance(node, ast.BinOp):
        op_typ = type(node.op)
        if op_typ not in ALLOWED_OPERATORS:
            raise ValueError("Operator not allowed")

        left = eval_node(node.left)
        right = eval_node(node.right)

        return ALLOWED_OPERATORS[op_typ](left,right)

    # Case 3: one operand with sign like -5
    if isinstance(node, ast.UnaryOp):
        op_typ = type(node.op)
        if op_typ not in ALLOWED_OPERATORS:
            raise ValueError("Operator not allowed")
        value = eval_node(node.operand)
        return ALLOWED_OPERATORS[op_typ](value)

    # Anything else is rejected
    raise ValueError("Expression not allowed")

def calculate(expression):
    tree = ast.parse(expression, mode="eval")
    return {"expression": expression, "result": eval_node(tree.body)}

def wikipedia_tool(args):
    topic = args.get('topic')

    if not isinstance(topic, str) or not topic.strip():
        return {"error": "topic must be a non-empty string", "retryable": False}
    else:
        try:
            return get_wikipedia_summary(topic)
        except requests.exceptions.RequestException:
            return {"error": "Wikipedia request failed (Timeout or Network problem)", "retryable":True}
        
def calculate_tool(args):
    expression = args.get('expression')

    if not isinstance(expression, str) or not expression.strip():
        return {"error": "expression must be a non-empty string", "retryable": False}
    else:
        try:
            return calculate(expression)
        except ZeroDivisionError:
            return {"error": "Division by zero", "retryable": False}
        except (ValueError, SyntaxError):
            return {"error": "Invalid expression. Use only numbers, + - * / and parentheses", "retryable": False}

def save_note_tool(args):
    note = args.get('note')

    if not isinstance(note, str) or not note.strip():
        return {"error": "note must be a non-empty string.", "retryable": False}
    if len(note) > 2000:
        return {"error": "note is too long (max characters 2000)", "retryable": False}

    with open(NOTES_FILE, "a", encoding='utf-8') as file:
        file.write(note.strip() + "\n\n")

    return {"status": "saved", "file": NOTES_FILE}

TOOL_FUNCTIONS = {
    "get_wikipedia_summary": wikipedia_tool,
    "calculate": calculate_tool,
    "save_note": save_note_tool,
}

NEEDS_APPROVAL = {"save_note"}

TOOLS = [
    {
        'type':'function',
        'function': {
            'name': 'get_wikipedia_summary',
            'description': 'Retrieve an introductory wikipedia summary for a topic.',
            'parameters':{
                'type': 'object',
                'properties': {
                    'topic': {'type':'string', 'description':'Exact Wikipedia article title, e.g. "Alan Turing" or "Baseball". Use the plain article name, not a question or keywords.'}
                },
                'required': ['topic'],
                'additionalProperties': False
            },
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'calculate',
            'description': (
                'Calculate an arithmatic expression. Use this for ANY calculation, '
                'even simple subtraction. Do not calculate in your head. '
                'Allowed: numbers, + - * / and parentheses. No words, units or variables.'
            ),
            'parameters': {
                'type': 'object',
                'properties': {
                    'expression': {'type':'string', 'description':'Mathematical expression to evaluate e.g. "10 + (20 / 2)"'}
                },
                'required': ['expression'],
                'additionalProperties': False
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'save_note',
            'description': (
                'Save a short note to a notes file. Use ONLY when user asks to save a note. '
                'The user must approve before anything is saved.'
            ),
            'parameters':{
                'type': 'object',
                'properties': {
                    'note': {'type': 'string', 'description': 'The note text to save, max 2000 characters.'}
                },
                'required': ['note'],
                'additionalProperties': False
            }
        }
    }
]