from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any
from ..schemas.solver import SolverOutput
from ..services.context import ContextManager

router = APIRouter()

# In a real app, use dependency injection
ctx_manager = ContextManager()

@router.post("/ingest/solver")
async def ingest_solver(data: SolverOutput, background_tasks: BackgroundTasks):
    return {"status": "ignored", "message": "Backend ingestion disabled. Use Frontend Chat Injection."}

@router.post("/ingest/graph")
async def ingest_graph(data: Dict[str, Any], background_tasks: BackgroundTasks):
    return {"status": "ignored", "message": "Backend ingestion disabled. Use Frontend Chat Injection."}

@router.post("/ingest/metadata")
async def ingest_metadata(data: Dict[str, Any], background_tasks: BackgroundTasks):
    return {"status": "ignored", "message": "Backend ingestion disabled. Use Frontend Chat Injection."}
