import os
import numpy as np
from typing import List, Dict, Any
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

class EmbeddingService:
    # Singleton storage for in-memory mode (shared across instances)
    _shared_store = []

    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = None
        if self.api_key and "sk-" in self.api_key:
             self.client = AsyncOpenAI(api_key=self.api_key)
        
        # Access the shared class variable
        self.vector_store = EmbeddingService._shared_store

    async def get_embedding(self, text: str) -> List[float]:
        """Get vector embedding for a string."""
        if not self.client:
            # Return random vector for mock
            return np.random.rand(1536).tolist()
        
        try:
            response = await self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Error getting embedding: {e}")
            return np.zeros(1536).tolist()

    async def add_document(self, text: str, metadata: Dict[str, Any] = None):
        """Mock adding document with embedding."""
        vector = await self.get_embedding(text)
        doc = {
            "text": text,
            "vector": vector,
            "metadata": metadata or {}
        }
        self.vector_store.append(doc)

    async def add_structured_data(self, table: str, id: str, data: Dict[str, Any], text_for_embedding: str):
        """
        Mock structured data addition.
        Just saves as a flat document with extra metadata.
        """
        metadata = data.copy()
        metadata["_table"] = table
        metadata["_id"] = id
        await self.add_document(text_for_embedding, metadata)

    async def search(self, query: str, top_k: int = 3, filters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Find most similar documents with optional filtering."""
        if not self.vector_store:
            return []

        query_vector = np.array(await self.get_embedding(query))
        
        results = []
        for doc in self.vector_store:
            # Filter check: if filters provided, doc metadata must contain all filter k/v pairs
            if filters:
                 # Check if filter is subset of metadata
                 # All items in filters must match items in doc['metadata']
                 matches = all(item in doc["metadata"].items() for item in filters.items())
                 if not matches:
                     continue

            # Cosine similarity: (A . B) / (||A|| * ||B||)
            # OpenAI embeddings are normalized, so dot product is sufficient approximation
            score = np.dot(query_vector, doc["vector"])
            results.append({
                "score": score,
                "text": doc["text"],
                "metadata": doc["metadata"]
            })
        
        # Sort by score desc
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]
