from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any, Union
from enum import Enum

# --- Request Schemas ---

class GraphContext(BaseModel):
    graph_id: str = Field(..., description="Unique ID of the graph (e.g., 'Total Water Production')")
    graph_description: str = Field(..., description="Contextual description of what the graph shows")
    x_axis_label: str = Field(..., description="Label for X Axis")
    y_axis_label: str = Field(..., description="Label for Y Axis")

class GraphAnalysisRequest(BaseModel):
    user_id: str = Field(..., description="User UUID")
    session_id: str = Field(..., description="Session UUID")
    graph_context: GraphContext
    data: List[Dict[str, Any]] = Field(..., description="Array of data points (e.g., date, value, capacity)")
    message: Optional[str] = Field(default=None, description="Specific user question or instruction for analysis")
    parameters: Optional[Dict[str, Any]] = Field(default={}, description="Optional params like focus_area, temperature")

# --- Response Schemas ---

class TrendDirection(str, Enum):
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    VOLATILE = "volatile"

class AnalysisResult(BaseModel):
    summary: str = Field(..., description="Markdown string of the main analysis")
    key_insights: List[str] = Field(..., description="Bullet points of key findings")
    trend_direction: TrendDirection

class AnalysisMetadata(BaseModel):
    processed_records: int
    ai_model_name: str

class GraphAnalysisResponse(BaseModel):
    status: str = "success"
    analysis: AnalysisResult
    metadata: AnalysisMetadata
