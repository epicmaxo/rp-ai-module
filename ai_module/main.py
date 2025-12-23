from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .endpoints import chat, summary, graph, ingest, context
from .middleware.auth import AuthMiddleware

app = FastAPI(
    title="RPTool AI Module",
    description="Independent AI module for interpreting RPTool solver outputs and graphs.",
    version="1.0.0"
)

# CORS Middleware (must be before auth middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Middleware
app.add_middleware(AuthMiddleware)

# Router Inclusion
app.include_router(chat.router)
app.include_router(summary.router)
app.include_router(graph.router)
app.include_router(ingest.router)
app.include_router(context.router)

@app.on_event("startup")
async def startup_event():
    """
    Initialize Database Schema if using PGVector.
    """
    import os
    from .models.pg_embeddings import PGVectorService
    
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        print(f"Connecting to Vector DB: {db_url}")
        try:
            service = PGVectorService(db_url)
            await service.initialize_db()
            print("Vector DB Initialized.")
        except Exception as e:
            print(f"Failed to initialize Vector DB: {e}")

@app.get("/")
async def root():
    return {"message": "RPTool AI Module is running. Access endpoints at /chat, /summary, /graph."}
