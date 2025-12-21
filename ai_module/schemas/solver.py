from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from .base import BaseMetadata

class ProductionStats(BaseModel):
    gas: float
    liquid: float
    water: float

class WeeklyResult(BaseModel):
    week_number: int = Field(..., ge=1, le=52)
    date: str
    total_production: ProductionStats
    constraints_hit: List[str] = Field(default_factory=list, description="List of bottlenecks encountered")
    well_activations: List[str] = Field(default_factory=list, description="Wells turned on this week")

class SolverOutput(BaseMetadata):
    scenario: str
    run_date: str
    weeks: List[WeeklyResult]
