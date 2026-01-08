from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime

class UserContext(BaseModel):
    """
    Tracks what the user is currently viewing/doing in the app.
    Frontend sends this whenever user navigates or changes view.
    """
    user_id: str
    session_id: str
    page: str  # e.g., "graph_view", "scenario_list", "solver_results"
    scenario_id: Optional[str] = None
    graph_id: Optional[str] = None
    section: Optional[str] = None  # e.g., "production", "constraints", "wells"
    filters: Optional[Dict[str, Any]] = None  # Any active filters
    visible_data: Optional[Dict[str, Any]] = None # Direct injection of frontend data (e.g. graph points)
    timestamp: Optional[datetime] = None

class ChatRequest(BaseModel):
    """Enhanced chat request with user context."""
    user_id: str
    session_id: str
    question: str
    context: Optional[UserContext] = None
