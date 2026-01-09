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
        Minimal Init. Tables are now auto-created on fly.
        """
        conn = await self._get_conn()
        try:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        finally:
            await conn.close()

    async def _ensure_table_exists(self, conn, table_name: str):
        """
        Dynamic Table Creator.
        User Requirement: "If there is no table for the new one it creates it".
        """
        # Sanitize table name to prevent injection/garbage
        safe_name = "".join(c for c in table_name if c.isalnum() or c == "_")
        full_name = f"ai_{safe_name}"
        
        # Check cache or DB (simple check via create if not exists)
        # We need a standard structure for ALL frontend data
        await conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {full_name} (
                id TEXT PRIMARY KEY, 
                content TEXT,           -- The search embedding text
                metadata JSONB,         -- The raw payload
                embedding vector(1536),
                last_updated TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        # Dynamic Index
        await conn.execute(f"""
            CREATE INDEX IF NOT EXISTS idx_{safe_name}_vec 
            ON {full_name} USING hnsw (embedding vector_cosine_ops);
        """)
        return full_name

    async def add_dynamic_data(self, key: str, id: str, data: Dict[str, Any], text_for_embedding: str):
        """
        Ingest any data type into its own auto-created table.
        key: 'dashboard_scenarios' -> table: 'ai_dashboard_scenarios'
        """
        embedding = await self._get_embedding(text_for_embedding)
        data_json = json.dumps(data)
        
        conn = await self._get_conn()
        try:
            table_name = await self._ensure_table_exists(conn, key)
            
            await conn.execute(f"""
                INSERT INTO {table_name} (id, content, metadata, embedding)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (id) DO UPDATE SET 
                    content = $2,
                    metadata = $3, 
                    embedding = $4,
                    last_updated = NOW();
            """, id, text_for_embedding, data_json, embedding)
        finally:
            await conn.close()

    async def search(self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Dynamic Federated Search.
        Finds ALL 'ai_*' tables and searches them all.
        """
        embedding = await self._get_embedding(query)
        conn = await self._get_conn()
        try:
            # 1. Discover all AI tables
            rows = await conn.fetch("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_name LIKE 'ai_%' 
                  AND table_schema = 'public'
            """)
            tables = [r['table_name'] for r in rows]
            
            if not tables:
                return []

            # 2. Construct Massive UNION Query
            # This covers "everything sent" as requested
            union_parts = []
            for t in tables:
                part = f"""
                    SELECT '{t}' as source, id, content, metadata, 1 - (embedding <=> $1) as score
                    FROM {t}
                """
                # Add basic filtering if sensible (filtering across dynamic schemas is tricky, 
                # we'll rely on semantic match primarily unless 'filters' key exists in metadata)
                union_parts.append(part)
            
            full_sql = " UNION ALL ".join(union_parts)
            full_sql += " ORDER BY score DESC LIMIT $2"
            
            # 3. Execute
            results = await conn.fetch(full_sql, embedding, top_k)
            
            # 4. Format
            out = []
            for r in results:
                out.append({
                    "text": f"[{r['source'].upper().replace('AI_', '')}] {r['content']}",
                    "metadata": json.loads(r['metadata']) if isinstance(r['metadata'], str) else r['metadata'],
                    "score": r['score']
                })
            return out
        finally:
            await conn.close()

    async def structured_query(self, table_name: str, filter_json: Optional[Dict[str, Any]] = None, sort_by: Optional[str] = None, order: str = "DESC", limit: int = 5) -> List[Dict[str, Any]]:
        """
        Tool-Accessible Querying.
        "connect ai to the db man directly... sorting and filtering everything"
        """
        conn = await self._get_conn()
        try:
            # Prevent injection on table name
            safe_table = f"ai_{''.join(c for c in table_name if c.isalnum() or c == '_')}"
            
            # Check if table exists
            exists = await conn.fetchval(
                "SELECT to_regclass($1)", 'public.' + safe_table
            )
            if not exists:
                return [{"error": f"Table {safe_table} does not exist."}]

            # Build SQL
            sql = f"SELECT id, content, metadata FROM {safe_table}"
            args = []
            
            # Filter Logic (JSONB Containment or Key check)
            if filter_json:
                # E.g. {"npv": 500} -> metadata @> '{"npv": 500}'
                sql += " WHERE metadata @> $1"
                args.append(json.dumps(filter_json))
            
            # Sort Logic
            if sort_by:
                # Need to know if sort field is in root or metadata. Assume metadata for generic JSON.
                # Cast to numeric if it looks like a number, else text. 
                # SAFE SQL: Using parameterized order is hard, usually static string injection for ORDER BY is acceptable if validated.
                safe_col = "".join(c for c in sort_by if c.isalnum() or c == "_")
                # Order: "score", "metadata->'kpis'->>'npv'", etc.
                # For simplicity, we assume generic JSON path sorting is hard to auto-guess.
                # Let's support sorting by a top-level key in metadata.
                sql += f" ORDER BY (metadata->>'{safe_col}')::numeric {order}" # forcing numeric sort for KPIs
            else:
                sql += f" ORDER BY last_updated {order}"
            
            # Limit
            sql += f" LIMIT {limit}"
            
            rows = await conn.fetch(sql, *args)
            return [dict(r) for r in rows]
            
        except Exception as e:
            return [{"error": str(e)}]
        finally:
            await conn.close()
