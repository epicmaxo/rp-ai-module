from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any

class BaseMetadata(BaseModel):
    """Base class for all heavy-duty metadata models."""
    model_config = ConfigDict(extra="ignore")  # robust to extra fields from backend

    description: Optional[str] = None
    source_system: str = "JRAS-2-Backend"
