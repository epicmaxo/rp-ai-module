import pytest
from unittest.mock import AsyncMock, patch
from ai_module.services.context import ContextManager

@pytest.mark.asyncio
async def test_context_sync():
    # Mock Ingestion and Embedding services
    with patch("ai_module.services.context.IngestionService") as MockIngestion, \
         patch("ai_module.services.context.EmbeddingService") as MockEmbeddings:
        
        mock_ingestion = MockIngestion.return_value
        mock_embeddings = MockEmbeddings.return_value
        
        # Setup mock data return
        mock_ingestion.fetch_project_data.return_value = {
            "blocks": [{"block_id": "B1", "formation": "F1", "target_gas_rate": 100}]
        }
        mock_ingestion.fetch_latest_solver_run.return_value = {}
        
        ctx = ContextManager()
        await ctx.sync_all()
        
        # Verify fetch called
        mock_ingestion.fetch_project_data.assert_called_once()
        
        # Verify document added (chunked text)
        mock_embeddings.add_document.assert_called()
        call_args = mock_embeddings.add_document.call_args[0]
        assert "Block B1" in call_args[0]

@pytest.mark.asyncio
async def test_context_retrieval():
     with patch("ai_module.services.context.EmbeddingService") as MockEmbeddings:
        mock_embeddings = MockEmbeddings.return_value
        mock_embeddings.search.return_value = [{"text": "Chunk 1", "score": 0.9}]
        
        ctx = ContextManager()
        result = await ctx.get_context("query")
        
        assert "retrieved_info" in result
        assert result["retrieved_info"][0] == "Chunk 1"
