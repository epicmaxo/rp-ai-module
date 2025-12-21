from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field
from .base import BaseMetadata

class DataPoint(BaseModel):
    x: Union[int, float, str]
    y: float
    meta: Optional[Dict[str, Any]] = None

class Annotation(BaseModel):
    x: Union[int, float, str]
    label: str

class GraphData(BaseMetadata):
    graph_id: str
    title: str
    type: str = Field(..., description="Chart type: line_chart, bar_chart, etc.")
    x_axis: str
    y_axis: str
    metadata: Dict[str, Any] = {}
    data: List[DataPoint]
    annotations: List[Annotation] = []
