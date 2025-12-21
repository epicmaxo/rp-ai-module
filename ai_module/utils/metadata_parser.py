from typing import Dict, Any, List, Optional

def parse_solver_output(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract relevant summary info from raw solver output.
    """
    return {
        "week": data.get("week"),
        "production": data.get("production", {}),
        "constraints": data.get("constraints_hit", [])
    }

def parse_graph_metadata(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract graph type and relevant axes/metadata.
    """
    return {
        "graph_id": data.get("graph_id"),
        "type": data.get("type"),
        "context": data.get("metadata", {})
    }
