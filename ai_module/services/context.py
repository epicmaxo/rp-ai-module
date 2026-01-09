import json
from typing import List, Dict, Any
import os
from datetime import datetime
from .ingestion import IngestionService
from ..models.embeddings import EmbeddingService
from ..models.pg_embeddings import PGVectorService

class ContextManager:
    def __init__(self):
        self.ingestion = IngestionService()
        
        # Check for Database URL to switch to Production Mode
        db_url = os.getenv("DATABASE_URL")
        if db_url:
            print("ContextManager: Using PGVector (Persistent).")
            self.embeddings = PGVectorService(db_url)
        else:
            print("ContextManager: Using NumPy (Volatile).")
            self.embeddings = EmbeddingService()

        # In a real app, this vector store would be persistent (Pinecone, ChromaDB)
        # Here we rely on the in-memory store in EmbeddingService

    async def sync_all(self, project_id: str = "PRJ-ALPHA"):
        """
        Fetch all data and re-index vectors.
        """
        print(f"Syncing context for project {project_id}...")
        
        # 1. Fetch Data
        blocks_data = await self.ingestion.fetch_project_data(project_id)
        solver_data = await self.ingestion.fetch_latest_solver_run("Base Plan")
        
        # 2. Index
        if blocks_data:
            await self.ingest_blocks(blocks_data)
        if solver_data:
            await self.ingest_solver_run(solver_data)

        print("Sync complete. Vectors indexed.")

    async def ingest_blocks(self, blocks_data: Dict[str, Any]):
        """Process and index block/well data directly."""
        if "blocks" in blocks_data:
            for block in blocks_data["blocks"]:
                # Chunk: Block Info
                text = f"Block {block.get('block_id')} (Formation: {block.get('formation')}) targets {block.get('target_gas_rate')} mmscf/d."
                await self.embeddings.add_document(text, metadata={"type": "block", "id": block.get("block_id")})
                
                # Chunk: Wells
                for well in block.get("wells", []):
                    text = f"Well {well.get('id')} in {block.get('block_id')} is {well.get('status')} (Curve: {well.get('type_curve')})."
                    await self.embeddings.add_document(text, metadata={"type": "well", "id": well.get("id")})

    async def ingest_solver_run(self, solver_data: Dict[str, Any]):
        """Process and index solver result data directly."""
        scenario_id = solver_data.get("scenario", "Base Plan") # Default or extract from top level
        
        if "weeks" in solver_data:
            for week in solver_data["weeks"]:
                # Only index interesting weeks (constraints or activations)
                if week.get("constraints_hit") or week.get("well_activations"):
                    text = (f"Week {week['week_number']}: "
                            f"Production Gas={week['total_production']['gas']}. "
                            f"Constraints: {', '.join(week['constraints_hit'])}. "
                            f"Activations: {', '.join(week['well_activations'])}.")
                    await self.embeddings.add_document(
                        text, 
                        metadata={
                            "type": "solver", 
                            "week": week['week_number'],
                            "scenario_id": scenario_id
                        }
                    )

    async def ingest_dynamic_payload(self, app_data: Dict[str, Any], user_id: str) -> Dict[str, Any]:
        """
        Generic Loop: "The context engine must cover everything."
        Returns verification stats for the contract.
        """
        tables = []
        row_count = 0
        
        for key, value in app_data.items():
            if not value: continue
            
            # If value is list, ingest items individually
            items = value if isinstance(value, list) else [value]
            tables.append(f"ai_{key}")
            
            for item in items:
                row_count += 1
                # Heuristic ID generation
                item_id = item.get("id") or item.get("name") or f"{key}-{os.urandom(4).hex()}"
                
                # Heuristic Text Summary (naive but effective for general JSON)
                text_summary = f"[{key}] {json.dumps(item)}"
                
                # Dynamic Ingest
                await self.embeddings.add_dynamic_data(
                    key=key,
                    id=str(item_id),
                    data=item, 
                    text_for_embedding=text_summary,
                    user_id=user_id
                )
        
        return {
            "tables_touched": tables,
            "rows_processed": row_count,
            "ingestion_id": f"ingest_{int(datetime.now().timestamp())}"
        }


    async def get_context(self, query: str, user_id: str = None, top_k: int = 5, filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Retrieve relevant context for a query with optional filtering AND SECURITY.
        """
        # Active Retrieval (filtered by user_id)
        results = await self.embeddings.search(query, top_k=top_k, filters=filters, user_id=user_id)
        
        # Format for LLM
        context_snippets = [r["text"] for r in results]
        
        return {
            "retrieved_info": context_snippets,
            # We can also inject global summaries or strict constraints here
            "system_note": "Context retrieved from active vector store."
        }
