from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any, List
from datetime import datetime

# --- Contract: Chat Endpoint ---

class ContextReference(BaseModel):
    """
    'Brain A' Context: What defines the user's current view.
    """
    current_page: Optional[str] = None
    focused_entities: Optional[Dict[str, Any]] = None # e.g. {"scenario_id": "scn_1"}

class ChatRequest(BaseModel):
    """
    Contract-Compliant Chat Request.
    """
    session_id: str
    user_id: str
    question: str
    context_reference: Optional[ContextReference] = None
    # Support legacy 'context' field for backward compatibility if needed, or remove.
    context: Optional[Dict[str, Any]] = None 
    
    model_config = ConfigDict(extra='allow')

# --- Contract: Ingestion Endpoint ---

class IngestPayload(BaseModel):
    """
    Contract-Compliant Ingestion Payload ("God Mode" Feed).
    Flexible: Accepts unknown fields (relationships, etc.) via extra='allow'.
    """
    type: str # "FULL_CONTEXT_SNAPSHOT" or "CONTEXT_DELTA"
    version: int
    user_id: str
    entities: Dict[str, Any] # The core data: { "scenarios": [...], "users": [...] }
    extra_metadata: Optional[Dict[str, Any]] = Field(default=None, alias="metadata")

    model_config = ConfigDict(extra='allow')

class UserContext(BaseModel):
    """
    Legacy Context Schema.
    Kept for 'context_tracker.py' compatibility.
    """
    user_id: str
    session_id: str
    page: str 
    scenario_id: Optional[str] = None
    graph_id: Optional[str] = None
    section: Optional[str] = None 
    filters: Optional[Dict[str, Any]] = None 
    visible_data: Optional[Dict[str, Any]] = None
    app_data: Optional[Dict[str, Any]] = None 
    timestamp: Optional[datetime] = None
