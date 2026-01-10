from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .endpoints import chat, summary, graph, ingest, context
from .middleware.auth import AuthMiddleware

app = FastAPI(
    title="RPTool AI Module",
    description="Independent AI module for interpreting RPTool solver outputs and graphs.",
    version="1.0.0"
)

# Security Middleware
app.add_middleware(AuthMiddleware)

# CORS Middleware (Added last to run first)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Router Inclusion
app.include_router(chat.router)
# app.include_router(summary.router) # Disabled per user request
app.include_router(graph.router)   # Enabled for Stateless Graph Analysis
app.include_router(ingest.router)
# app.include_router(context.router) # Disabled per user request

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
            
    # Always sync fixtures on startup (for demo/dev consistency)
    from .services.context import ContextManager
    try:
        print("Pre-loading data fixtures...")
        ctx = ContextManager()
        await ctx.sync_all()
        print("Data fixtures loaded.")
    except Exception as e:
        print(f"Failed to load fixtures: {e}")

@app.get("/")
async def root():
    return {"message": "RPTool AI Module is running. Access endpoints at /chat, /summary, /graph."}
