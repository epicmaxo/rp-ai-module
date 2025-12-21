import os
import json
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional
from ..models.llm_model import LLMService
from ..services.context import ContextManager

router = APIRouter()
llm_service = LLMService()

# Preload fixtures for demo context if not provided
FIXTURES_DIR = Path(__file__).parent.parent.parent / "data" / "fixtures"

def load_fixture(name: str) -> Dict[str, Any]:
    path = FIXTURES_DIR / name
    if path.exists():
        with open(path, "r") as f:
            return json.load(f)
    return {}

class ChatRequest(BaseModel):
    question: str
    context: Optional[Dict[str, Any]] = None

@router.post("/chat")
async def chat_endpoint(request: ChatRequest):
    """
    Answer a question using retrieved context from the active vector store.
    """
    try:
        # Initialize Context Manager (singleton pattern in real app)
        ctx_manager = ContextManager()
        
        # If no explicit context provided, use vector retrieval
        if not request.context:
            # For demo: Sync first to ensure we have data (in prod, sync is background job)
            await ctx_manager.sync_all() 
            context = await ctx_manager.get_context(request.question)
        else:
            context = request.context

        response = await llm_service.generate_answer(request.question, context)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
