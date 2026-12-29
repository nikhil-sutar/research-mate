from fastapi import FastAPI

from researchmate.schemas import ChatRequest, ApprovalRequest, AgentResponse
from researchmate.agent import start_session, resume_session
from researchmate.errors import register_exception_handlers

app = FastAPI()
register_exception_handlers(app)

@app.post('/chat', response_model=AgentResponse)
def chat(req: ChatRequest):
    response = start_session(req.message)
    return response

@app.post('/approve/{thread_id}', response_model=AgentResponse)
def approve(thread_id: str, req: ApprovalRequest):
    decision = req.approved
    interrupt_id = req.interrupt_id
    response = resume_session(decision, thread_id, interrupt_id)
    return response