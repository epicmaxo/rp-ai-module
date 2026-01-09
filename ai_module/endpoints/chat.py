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
    Context-aware chat endpoint.
    Uses user's current page/graph/scenario to provide relevant answers.
    
    Frontend should send user_id, session_id, and current context.
    """
    try:
        ctx_manager = ContextManager()
        
        # Get user's current context if not provided in request
        if not request.context:
            user_context = await context_tracker.get_context(request.user_id, request.session_id)
        else:
            user_context = request.context.dict() if hasattr(request.context, 'dict') else request.context
        
        # Build search query with context filters
        search_filters = {}
        if user_context:
            if user_context.get('scenario_id'):
                search_filters['scenario_id'] = user_context['scenario_id']
            if user_context.get('graph_id'):
                search_filters['graph_id'] = user_context['graph_id']
        
        # Retrieve relevant context from vector store
        retrieved_context = await ctx_manager.get_context(
            request.question,
            filters=search_filters
        )
        
        # Add user context metadata to the response
        retrieved_context['user_context'] = user_context
        
        # FEATURE: AUTO-PERSIST FRONTEND DATA
        # If the frontend sent 'app_data', save it to the Vector DB asynchronously.
        if user_context and 'app_data' in user_context:
            app_data = user_context['app_data']  # Type: Dict
            
            # 1. Ingest Scenarios (if list provided)
            if 'dashboard_scenarios' in app_data:
                # Wrap in dict for generic ingest if needed, or iterate
                # For now, simplistic ingestion of raw text summaries
                 background_tasks.add_task(ctx_manager.ingest_metadata, {"dashboard_scenarios": app_data['dashboard_scenarios']})

            # 2. Ingest Detailed Scenario Output
            if 'current_scenario_output' in app_data:
                # This matches the 'solver' schema roughly
                solver_data = {
                    "scenario": user_context.get("scenario_id", "Unknown"),
                    "weeks": [], # Populate if we want full structure, or just index raw
                    "raw_output": app_data['current_scenario_output']
                }
                # specialized ingest or generic? Let's use generic text for now to be safe
                background_tasks.add_task(ctx_manager.embeddings.add_document, 
                    f"Solver Output for {user_context.get('scenario_id')}: {json.dumps(app_data['current_scenario_output'])[:1000]}...",
                    {"type": "solver_frontend", "id": user_context.get('scenario_id')}
                )

            # 3. Ingest Active Graph
            if 'visible_graph' in app_data:
                graph_wrapper = {"graphs": [app_data['visible_graph']]}
                background_tasks.add_task(ctx_manager.ingest_graphs, graph_wrapper)

        response = await llm_service.generate_answer(request.question, retrieved_context)
        
        # Include context metadata in response
        response['context_used'] = {
            'page': user_context.get('page') if user_context else None,
            'scenario_id': user_context.get('scenario_id') if user_context else None,
            'graph_id': user_context.get('graph_id') if user_context else None,
            'persisted': bool(user_context.get('app_data'))
        }
        
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
