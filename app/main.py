import groq
from fastapi import FastAPI, HTTPException

from .schemas import ChatRequest, ApprovalRequest, AgentResponse
from .agents import start_run, resume_run

app = FastAPI(title="ResearchMate")

@app.post("/chat", response_model=AgentResponse)
def chat(req: ChatRequest):
    try:
        return start_run(req.message)
    except groq.APIError:
        raise HTTPException(status_code=502, detail="LLM Provider error")


@app.post("/approval/{pending_id}", response_model=AgentResponse)
def approve(pending_id: str, req: ApprovalRequest):
    try:
        print("Approved: ", req.approved)
        result = resume_run(pending_id, req.approved)
    except groq.APIError as e:
        raise HTTPException(status_code=502, detail=f"LLM Provider error. Error: {e}")

    if result is None:
        raise HTTPException(status_code=404, detail="Unknown or already used approval")

    return result


