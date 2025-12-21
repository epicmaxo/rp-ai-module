from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any
from ..schemas.solver import SolverOutput
from ..services.context import ContextManager

router = APIRouter()

# In a real app, use dependency injection
ctx_manager = ContextManager()

@router.post("/ingest/solver")
async def ingest_solver(data: SolverOutput, background_tasks: BackgroundTasks):
    """
    Receive SOLVER METADATA from backend and index it in the background.
    """
    try:
        raw_data = data.model_dump()
        background_tasks.add_task(ctx_manager.ingest_solver_run, raw_data)
        return {"status": "accepted", "message": "Solver data queued for indexing."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ingest/graph")
async def ingest_graph(data: Dict[str, Any], background_tasks: BackgroundTasks):
    """
    Receive GRAPH definition (JSON) and index it.
    Input can be a single graph object or a wrapper {"graphs": [...]}.
    """
    try:
        # If strict Pydantic needed, use GraphData schema. 
        # For flexibility accepting wrappers, using Dict.
        background_tasks.add_task(ctx_manager.ingest_graphs, data)
        return {"status": "accepted", "message": "Graph data queued for indexing."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ingest/metadata")
async def ingest_metadata(data: Dict[str, Any], background_tasks: BackgroundTasks):
    """
    Receive generic metadata (Blocks, Projects, GCPs).
    """
    try:
        # Route to appropriate handler
        if "blocks" in data:
             background_tasks.add_task(ctx_manager.ingest_blocks, data)
        else:
             # Fallback generic ingestion (could add specific generic Handler)
             return {"status": "ignored", "message": "No specific handler for this metadata type."}

        return {"status": "accepted", "message": "Metadata queued for indexing."}
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))
