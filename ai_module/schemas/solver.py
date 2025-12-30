from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from .base import BaseMetadata

class ProductionStats(BaseModel):
    gas: float = 0.0
    condensate: float = 0.0
    water: float = 0.0

class ComponentStats(BaseModel):
    capacity: float = 0.0
    from_primary: float = 0.0
    from_mpbs: float = 0.0
    total: float = 0.0

class FacilityStats(BaseModel):
    gas: ComponentStats
    water: ComponentStats
    condensate: ComponentStats
    constraints: List[str] = Field(default_factory=list)

class GcpStats(BaseModel):
    gcp_id: str
    gas: ComponentStats
    water: ComponentStats
    condensate: ComponentStats

class WeeklyResult(BaseModel):
    week_number: int = Field(..., ge=0)  # Allow week 0
    date: str
    scenario: FacilityStats = Field(..., description="Scenario Level (Central Facility) Stats")
    gcps: List[GcpStats] = Field(default_factory=list, description="List of GCPs")
    
    # Keeping these for backward compatibility/simpler views if needed, 
    # but likely the 'scenario' field above replaces 'total_production'
    # constraints_hit: List[str] = Field(default_factory=list) 
    # well_activations: List[str] = Field(default_factory=list)

class SolverOutput(BaseMetadata):
    scenario: str
    run_date: str
    weeks: List[WeeklyResult]
