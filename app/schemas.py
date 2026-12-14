from typing import Optional
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

class ApprovalRequest(BaseModel):
    approved: bool

class AgentResponse(BaseModel):
    status: str
    answer: Optional[str] = None
    pending_id: Optional[str] = None
    note: Optional[str] = None
    note_saved: Optional[bool] = None
    trace: list = [] 

