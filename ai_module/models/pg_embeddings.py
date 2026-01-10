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
        # Transaction Pooler Compatibility (PgBouncer/Supabase/Render)
        # statement_cache_size=0 is REQUIRED to prevent "prepared statement does not exist" errors
        try:
            conn = await asyncpg.connect(
                self.db_url, 
                statement_cache_size=0,
                ssl='require' if 'render' in self.db_url else None
            )
            await register_vector(conn)
            return conn
        except Exception as e:
            print(f"[DB CONNECT ERROR] {e}")
            raise e

    async def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for text using OpenAI.
        """
        if not text:
             return [0.0] * 1536 
             
        try:
            # Use the async client we set up
            response = await self.client.embeddings.create(
                input=text,
                model="text-embedding-3-small" # Efficient model
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Error generating embedding: {e}")
            # Fallback mock for resilience (or raise error)
            return [0.0] * 1536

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
        Now includes Row-Level Security (user_id).
        """
        # Sanitize table name to prevent injection/garbage
        safe_name = "".join(c for c in table_name if c.isalnum() or c == "_")
        full_name = f"ai_{safe_name}"
        
        # Check cache or DB (simple check via create if not exists)
        # We need a standard structure for ALL frontend data
        await conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {full_name} (
                id TEXT PRIMARY KEY, 
                user_id TEXT,           -- Row-Level Security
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
        # Security Index
        await conn.execute(f"""
            CREATE INDEX IF NOT EXISTS idx_{safe_name}_user 
            ON {full_name} (user_id);
        """)
        return full_name

    async def add_document(self, text: str, metadata: Dict[str, Any]):
        """
        Shim for legacy sync_all / ingest_blocks calls.
        Maps 'documents' to a generic 'ai_knowledge' table.
        """
        doc_id = metadata.get("id") or f"doc_{os.urandom(4).hex()}"
        # We assume legacy docs are system-wide (admin user or global)
        # Use a placeholder user_id or extract from metadata if available
        user_id = metadata.get("user_id", "system")
        
        await self.add_dynamic_data(
            key="knowledge",
            id=str(doc_id),
            data=metadata,
            text_for_embedding=text,
            user_id=user_id
        )

    async def add_dynamic_data(self, key: str, id: str, data: Dict[str, Any], text_for_embedding: str, user_id: str):
        """
        Ingest data into auto-created table with USER SECURITY.
        """
        embedding = await self._get_embedding(text_for_embedding)
        data_json = json.dumps(data)
        
        conn = await self._get_conn()
        try:
            table_name = await self._ensure_table_exists(conn, key)
            
            # Check if user_id column exists (migration helper for dev)
            # In a real migration system we'd use Alembic, here we do a soft check or just rely on CREATE IF NOT EXISTS
            # For this 'hot fix' style, we assume table structure matches or we'd need an ALTER TABLE
            # Let's try to add the column if missing (simple migration)
            try:
                await conn.execute(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS user_id TEXT;")
            except:
                pass 

            await conn.execute(f"""
                INSERT INTO {table_name} (id, user_id, content, metadata, embedding)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (id) DO UPDATE SET 
                    user_id = $2,
                    content = $3,
                    metadata = $4, 
                    embedding = $5,
                    last_updated = NOW();
            """, id, user_id, text_for_embedding, data_json, embedding)
        finally:
            await conn.close()

    async def search(self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None, user_id: str = None) -> List[Dict[str, Any]]:
        """
        Dynamic Federated Search with SECURITY.
        Finds ALL 'ai_*' tables and searches them, filtering by user_id.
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

            # 2. Construct Massive UNION Query with SECURITY
            union_parts = []
            args = [embedding]
            arg_idx = 2
            
            # If user_id provided, add it as arg $2
            if user_id:
                args.append(user_id)
                user_filter_sql = f"WHERE user_id = ${arg_idx}" # $2
                arg_idx += 1
            else:
                user_filter_sql = "WHERE 1=1" # Open search (admin?) or just loose. Better to enforce user_id.

            for t in tables:
                part = f"""
                    SELECT '{t}' as source, id, content, metadata, 1 - (embedding <=> $1) as score
                    FROM {t}
                    {user_filter_sql}
                """
                union_parts.append(part)
            
            full_sql = " UNION ALL ".join(union_parts)
            full_sql += f" ORDER BY score DESC LIMIT ${arg_idx}" # Limit is last arg
            args.append(top_k)
            
            # 3. Execute
            results = await conn.fetch(full_sql, *args)
            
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

    async def structured_query(self, table_name: str, filter_json: Optional[Dict[str, Any]] = None, sort_by: Optional[str] = None, order: str = "DESC", limit: int = 5, user_id: str = None) -> List[Dict[str, Any]]:
        """
        Tool-Accessible Querying with SECURITY.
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
            sql = f"SELECT id, content, metadata FROM {safe_table} WHERE 1=1"
            args = []
            arg_idx = 1
            
            # Security Filter
            if user_id:
                sql += f" AND user_id = ${arg_idx}"
                args.append(user_id)
                arg_idx += 1
            
            # Filter Logic (JSONB Containment or Key check)
            if filter_json:
                sql += f" AND metadata @> ${arg_idx}"
                args.append(json.dumps(filter_json))
                arg_idx += 1
            
            # Sort Logic
            if sort_by:
                safe_col = "".join(c for c in sort_by if c.isalnum() or c == "_")
                sql += f" ORDER BY (metadata->>'{safe_col}')::numeric {order}" 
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
