from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any
from ..schemas.solver import SolverOutput
from ..services.context import ContextManager

router = APIRouter()

# In a real app, use dependency injection
ctx_manager = ContextManager()

from ..schemas.context import UserContext, IngestPayload

@router.post("/ingest/context")
async def ingest_frontend_context(payload: IngestPayload):
    """
    Dedicated Frontend Ingestion Endpoint (The 'God Mode' Feed).
    Contract-compliant: Returns verification stats.
    """
    try:
        # DBG: Log incoming payload
        print(f"DEBUG: Ingest called. User: {payload.user_id}, Type: {payload.type}")
        print(f"DEBUG: Entities keys: {list(payload.entities.keys())}")
        
        # 1. Extract Core Data
        data_to_ingest = payload.entities
        
        if not data_to_ingest:
             print("DEBUG: No entities found.")
             return {"status": "ignored", "message": "No entities found in payload."}

        # 2. Process (Awaiting to get stats for verification)
        # We process inline to return the accurate count as requested by contract.
        # PASS user_id for Row-Level Security
        print("DEBUG: Calling ingest_dynamic_payload...")
        stats = await ctx_manager.ingest_dynamic_payload(data_to_ingest, payload.user_id)
        print(f"DEBUG: Stats returned: {stats}")
        
        # 3. Contract Response
        return {
            "status": "success",
            "message": "Ingestion complete",
            "verification": stats
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
