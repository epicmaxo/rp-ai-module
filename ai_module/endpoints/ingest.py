from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any
from ..schemas.solver import SolverOutput
from ..services.context import ContextManager

router = APIRouter()

# In a real app, use dependency injection
ctx_manager = ContextManager()

from ..schemas.context import UserContext

@router.post("/ingest/context")
async def ingest_frontend_context(context: UserContext, background_tasks: BackgroundTasks):
    """
    Dedicated Frontend Ingestion Endpoint.
    Allows frontend to sync 'app_data' (State) without chatting.
    Triggers Auto-Table Creation.
    """
    try:
        if context.app_data:
            # Re-use the dynamic ingestor we just built
            background_tasks.add_task(ctx_manager.ingest_dynamic_payload, context.app_data)
            keys_received = ", ".join(context.app_data.keys())
            return {
                "status": "success", 
                "message": f"Yes, we received data for [{keys_received}]. It is being persisted to the Database now."
            }
        
        return {"status": "ignored", "message": "No app_data provided."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
