from fastapi import APIRouter, HTTPException, Header, Depends
from ..schemas.analysis import GraphAnalysisRequest, GraphAnalysisResponse
from ..models.llm_model import LLMService
import os

router = APIRouter()
llm_service = LLMService()

# Secure API Key Check
async def verify_api_key(x_api_key: str = Header(...)):
    # Hardcoded or Env Var - matching the one in ingest.py
    valid_key = os.getenv("API_KEY", "56116b10d4ccc9780e2b4c4db396e41af3673e1cc2eea1d89d15c3f1f2cf119f")
    if x_api_key != valid_key:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return x_api_key

@router.post("/analyze/graph", response_model=GraphAnalysisResponse)
async def analyze_graph_endpoint(
    request: GraphAnalysisRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    Stateless Graph Analysis Endpoint.
    Does NOT use Vector DB. Purely based on payload data.
    """
    try:
        # 1. Prepare Data for AI
        # We dump the whole request to JSON for the AI to read
        ai_input = request.dict()
        
        # 2. Call LLM Service (New Method)
        analysis_json = await llm_service.analyze_graph(ai_input)
        
        # 3. Construct Response
        return GraphAnalysisResponse(
            status="success",
            analysis=analysis_json,
            metadata={
                "processed_records": len(request.data),
                "ai_model_name": "gpt-4o"
            }
        )

    except Exception as e:
        print(f"GRAPH API ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
