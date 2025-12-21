import json
from pathlib import Path
from typing import Dict, Any

# In a real scenario, this would use httpx to call the backend API
# For now, we simulate "fetching" by reading the fixtures we created

class IngestionService:
    def __init__(self):
        self.fixtures_dir = Path(__file__).parent.parent.parent / "data" / "fixtures"

    async def fetch_project_data(self, project_id: str) -> Dict[str, Any]:
        """
        Simulate fetching static data (Blocks, Wells, GCPs).
        """
        # Simulate API call latency if needed
        # await asyncio.sleep(0.1)
        
        path = self.fixtures_dir / "blocks.json"
        if path.exists():
            with open(path, "r") as f:
                data = json.load(f)
                # In real app, filter by project_id
                return data
        return {}

    async def fetch_latest_solver_run(self, scenario_id: str) -> Dict[str, Any]:
        """
        Simulate fetching dynamic solver results.
        """
        path = self.fixtures_dir / "solver_output.json"
        if path.exists():
            with open(path, "r") as f:
                return json.load(f)
        return {}

    async def fetch_graphs(self, graph_ids: list) -> Dict[str, Any]:
        """
        Simulate fetching graph definitions.
        """
        path = self.fixtures_dir / "graphs.json"
        if path.exists():
            with open(path, "r") as f:
                return json.load(f)
        return {"graphs": []}
