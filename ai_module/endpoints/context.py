from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any
from datetime import datetime
from ..schemas.context import UserContext
from ..services.context_tracker import ContextTracker

router = APIRouter(prefix="/context", tags=["context"])
tracker = ContextTracker()

@router.post("/update")
async def update_user_context(context: UserContext, background_tasks: BackgroundTasks):
    """
    Receives real-time updates about what the user is viewing.
    Frontend calls this whenever user navigates or changes view.
    
    This allows the AI to provide context-aware responses based on
    what the user is currently looking at.
    """
    try:
        # Add timestamp if not provided
        if not context.timestamp:
            context.timestamp = datetime.utcnow()
        
        # Store context in background (non-blocking)
        background_tasks.add_task(tracker.store_context, context)
        
        return {
            "status": "accepted",
            "message": f"Context updated for user {context.user_id}",
            "context": {
                "page": context.page,
                "scenario_id": context.scenario_id,
                "graph_id": context.graph_id
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/current/{user_id}/{session_id}")
async def get_current_context(user_id: str, session_id: str):
    """
    Retrieves the current context for a user session.
    Used internally by chat endpoint to understand what user is viewing.
    """
    try:
        context = await tracker.get_context(user_id, session_id)
        if not context:
            return {
                "message": "No context found for this session",
                "context": None
            }
        return {"context": context}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
