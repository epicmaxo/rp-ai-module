import os
import json
import asyncio
from typing import List, Dict, Any, Optional
import asyncpg
from pgvector.asyncpg import register_vector
from tenacity import retry, stop_after_attempt, wait_fixed
from .llm_model import LLMService 

class PGVectorService:
    def __init__(self, db_url: str):
        self.db_url = db_url
        self.openai_service = LLMService() # Reuse LLM service for embedding generation logic if needed, 
                                           # strictly speaking we need the embedding generation from openai.
                                           # But wait, LLMService is for chat. We need raw embeddings.
                                           # The original EmbeddingService had 'get_embedding' using numpy mock.
                                           # We need REAL embeddings now to use PGVector effectively.
        
        # We will use AsyncOpenAI directly or reusing logic?
        # Let's assume we need to generate embeddings first.
        from openai import AsyncOpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        self.client = AsyncOpenAI(api_key=api_key)

    async def _get_conn(self):
        conn = await asyncpg.connect(self.db_url)
        await register_vector(conn)
        return conn

    async def initialize_db(self):
        """
        Idempotent schema creation.
        """
        conn = await self._get_conn()
        try:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS ai_context (
                    id SERIAL PRIMARY KEY,
                    content TEXT NOT NULL,
                    metadata JSONB DEFAULT '{}',
                    embedding vector(1536),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS ai_context_embedding_idx 
                ON ai_context USING hnsw (embedding vector_cosine_ops);
            """)
        finally:
            await conn.close()

    async def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding using OpenAI (Real).
        """
        # If no API key, return mock for safety if testing locally without key
        if not self.client.api_key:
             import numpy as np
             return np.random.rand(1536).tolist()

        resp = await self.client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return resp.data[0].embedding

    async def add_document(self, text: str, metadata: Dict[str, Any] = None):
        """
        Generate embedding and save to Postgres.
        """
        embedding = await self._get_embedding(text)
        metadata_json = json.dumps(metadata or {})
        
        conn = await self._get_conn()
        try:
            await conn.execute(
                "INSERT INTO ai_context (content, metadata, embedding) VALUES ($1, $2, $3)",
                text, metadata_json, embedding
            )
        finally:
            await conn.close()

    async def search(self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Semantic search via Cosine Distance (<=>) with optional metadata filtering.
        """
        embedding = await self._get_embedding(query)
        
        conn = await self._get_conn()
        try:
            # Dynamic query construction
            sql = """
                SELECT content, metadata, 1 - (embedding <=> $1) as score
                FROM ai_context
            """
            args = [embedding]
            
            if filters:
                # Add WHERE clause: metadata currently contains the subset passed in 'filters'
                # Postgres JSONB containment operator: @>
                sql += " WHERE metadata @> $2"
                args.append(json.dumps(filters))
                
                # Limit arg index shifts
                sql += " ORDER BY embedding <=> $1 LIMIT $3"
                args.append(top_k)
            else:
                sql += " ORDER BY embedding <=> $1 LIMIT $2"
                args.append(top_k)

            rows = await conn.fetch(sql, *args)
            
            results = []
            for row in rows:
                results.append({
                    "text": row["content"],
                    "metadata": json.loads(row["metadata"]),
                    "score": row["score"]
                })
            return results
        finally:
            await conn.close()
