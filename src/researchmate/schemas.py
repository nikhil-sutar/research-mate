# schemas.py
from typing import Optional
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

class ApprovalRequest(BaseModel):
    approved: bool
    interrupt_id: str

class AgentResponse(BaseModel):
    status: str
    message: str
    thread_id: Optional[str] = None
    interrupt_id: Optional[str] = None
    note_saved: bool = False