from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Dict, Any
from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from ai_engine.chatbot.memory_chat import MemoryChat

router = APIRouter(prefix="/chat", tags=["AI Chat Assistant"])

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    references: List[Dict[str, Any]]

@router.post("", response_model=ChatResponse)
def ask_assistant(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Interact with the Personal Historian AI Chat Assistant. 
    It will reference your diary entries and uploaded files to answer questions.
    """
    res = MemoryChat.generate_chat_response(db, current_user.id, request.message)
    return ChatResponse(
        response=res["response"],
        references=res["references"]
    )
