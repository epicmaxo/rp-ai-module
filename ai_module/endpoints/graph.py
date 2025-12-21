from fastapi import APIRouter, HTTPException
from ..schemas.graph import GraphData
from ..models.llm_model import LLMService

router = APIRouter()
llm_service = LLMService()

@router.post("/graph")
async def graph_endpoint(request: GraphData):
    """
    Explain trends and patterns in graph data.
    Uses strict Pydantic validation via GraphData schema.
    """
    try:
        data_points = [p.model_dump() for p in request.data]
        metadata = request.model_dump(include={"title", "type", "x_axis", "y_axis", "annotations", "metadata"})
        
        response = await llm_service.explain_graph(request.graph_id, data_points, metadata)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
