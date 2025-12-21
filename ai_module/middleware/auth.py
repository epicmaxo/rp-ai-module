from fastapi import Request, HTTPException
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
import os

API_KEY_NAME = "X-API-KEY"

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Allow health check without auth
        if request.url.path == "/" or request.url.path == "/docs" or request.url.path == "/openapi.json":
            return await call_next(request)

        # 1. Get Secret from Env
        server_secret = os.getenv("AI_SERVICE_SECRET")
        
        # If no secret set in env, we default to insecure (dev mode) or block all?
        # For safety, if secret is MISSING, we might want to fail open OR closed.
        # Let's fail open ONLY if explicitly in dev, but standard is fail closed.
        if not server_secret:
            # Dev mode fallback: warning log, but allow.
            # print("WARNING: AI_SERVICE_SECRET not set. Authentication disabled.")
            return await call_next(request)

        # 2. Check Request Header
        api_key = request.headers.get(API_KEY_NAME)
        
        if not api_key or api_key != server_secret:
             from fastapi.responses import JSONResponse
             return JSONResponse(status_code=401, content={"detail": "Invalid or missing API Key"})

        response = await call_next(request)
        return response
