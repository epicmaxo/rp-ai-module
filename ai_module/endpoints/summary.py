from fastapi import APIRouter, HTTPException
from ..schemas.solver import SolverOutput
from ..models.llm_model import LLMService

router = APIRouter()
llm_service = LLMService()

@router.post("/summary")
async def summary_endpoint(request: SolverOutput):
    """
    Generate a structured summary for a scenario or dataset.
    Uses strict Pydantic validation via SolverOutput schema.
    """
    try:
        # Pydantic model dump to dict for the LLM
        data_dict = request.model_dump()
        scenario_name = data_dict.pop("scenario", "Unknown Scenario")
        
        response = await llm_service.summarize(scenario_name, data_dict)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
