from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from ..schemas.context import UserContext

class ContextTracker:
    """
    Tracks user context (what page/graph they're viewing) in memory.
    In production, this would use Redis or similar for distributed systems.
    """
    
    def __init__(self):
        # In-memory storage: {user_id: {session_id: UserContext}}
        self.contexts: Dict[str, Dict[str, UserContext]] = {}
    
    async def store_context(self, context: UserContext):
        """Store or update user context."""
        user_id = context.user_id
        session_id = context.session_id
        
        if user_id not in self.contexts:
            self.contexts[user_id] = {}
        
        self.contexts[user_id][session_id] = context
        print(f"Context updated: User {user_id} on page '{context.page}' viewing scenario '{context.scenario_id}'")
    
    async def get_context(self, user_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve current context for a user session."""
        if user_id in self.contexts and session_id in self.contexts[user_id]:
            context = self.contexts[user_id][session_id]
            
            # Check if context is stale (older than 1 hour)
            if context.timestamp:
                age = datetime.utcnow() - context.timestamp
                if age > timedelta(hours=1):
                    print(f"Context for {user_id}/{session_id} is stale ({age})")
                    return None
            
            return {
                "page": context.page,
                "scenario_id": context.scenario_id,
                "graph_id": context.graph_id,
                "section": context.section,
                "filters": context.filters,
                "timestamp": context.timestamp.isoformat() if context.timestamp else None
            }
        return None
    
    async def clear_context(self, user_id: str, session_id: str):
        """Clear context for a session (e.g., on logout)."""
        if user_id in self.contexts and session_id in self.contexts[user_id]:
            del self.contexts[user_id][session_id]
            print(f"Context cleared for {user_id}/{session_id}")
