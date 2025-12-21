from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from .base import BaseMetadata

class Well(BaseMetadata):
    id: str = Field(..., description="Unique well identifier (e.g., W-101)")
    status: Literal["active", "inactive", "planned", "shut-in"]
    type_curve: str
    spud_date: Optional[str] = None
    reason: Optional[str] = Field(None, description="Reason for status (e.g., water_cut_limit)")

class Block(BaseMetadata):
    block_id: str
    formation: Optional[str] = None
    target_gas_rate: float = Field(..., gt=0, description="Target rate in mmscf/d")
    gcp_id: str
    wells: List[Well] = []

class GCP(BaseMetadata):
    id: str
    capacity_mmscf: float
    location: Optional[str] = None
    current_utilization: Optional[float] = None
