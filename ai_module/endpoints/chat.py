import os
import json
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional
from ..models.llm_model import LLMService
from ..services.context import ContextManager
from ..services.context_tracker import ContextTracker
from ..schemas.context import ChatRequest as ContextChatRequest

router = APIRouter()
llm_service = LLMService()
context_tracker = ContextTracker()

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
    
    LEGACY: Accepts simple question without user context.
    For context-aware responses, use /chat/contextual instead.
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

@router.post("/chat/contextual")
async def contextual_chat_endpoint(request: ContextChatRequest, background_tasks: BackgroundTasks):
    """
    Context-aware chat endpoint (Compliant with Integration Contract).
    Uses 'context_reference' (Brain A) to filter 'Brain B' (DB) results.
    """
    try:
        ctx_manager = ContextManager()
        
        # 1. Resolve Context (Brain A)
        user_context_map = {}
        search_filters = {}
        
        if request.context_reference:
            # New Contract Path
            ref = request.context_reference
            user_context_map = {
                "page": ref.current_page,
                "entities": ref.focused_entities
            }
            # Extract filters from focused entities
            if ref.focused_entities:
                if "scenario_id" in ref.focused_entities:
                    search_filters["scenario_id"] = ref.focused_entities["scenario_id"]
                if "graph_id" in ref.focused_entities:
                    search_filters["graph_id"] = ref.focused_entities["graph_id"]
                    
        elif request.context:
            # Backward Compatibility / Legacy
            user_context_map = request.context if isinstance(request.context, dict) else request.context.dict()
            if "scenario_id" in user_context_map and user_context_map["scenario_id"]:
                 search_filters["scenario_id"] = user_context_map["scenario_id"]
        
        else:
            # Fallback to Tracker
            user_context_map = await context_tracker.get_context(request.user_id, request.session_id)

        # 2. Retrieve & Search (Brain B)
        # We search the DB using the filters derived from Brain A + SECURITY (User ID)
        retrieved_context = await ctx_manager.get_context(
            request.question,
            user_id=request.user_id, # <--- SECURITY ENFORCEMENT
            filters=search_filters
        )
        
        # 3. Generate Answer
        # We pass the "Brain A" context ref so the LLM knows what user is looking at.
        # AND user_id for secure tool execution.
        retrieved_context['user_context'] = user_context_map
        response = await llm_service.generate_answer(request.question, retrieved_context, user_id=request.user_id)
        
        # 4. Response Metadata
        response['sources_used'] = list(set(r['text'].split("]")[0].replace("[", "") for r in retrieved_context.get('retrieved_info', [])))
        
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
