# Production Deployment Guide

## Quick Start (5 Minutes to Production)

### 1. Set Environment Variables
Create `.env` file in project root:
```bash
# Required
OPENAI_API_KEY=sk-proj-your-key-here
AI_SERVICE_SECRET=generate-a-secure-random-key-here

# Recommended for Production
DATABASE_URL=postgresql://user:password@localhost:5432/rptool_db
```

### 2. Deploy with Docker
```bash
docker-compose up -d
```

### 3. Verify
```bash
# Health check
curl http://localhost:8000/

# Test with API key
curl -X POST http://localhost:8000/chat \
  -H "X-API-KEY: your-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"question": "test"}'
```

---

## Production Enhancements (Optional)

### Rate Limiting (Recommended)

Install dependency:
```bash
pip install slowapi
```

Add to `requirements.txt`:
```
slowapi==0.1.9
```

Update `ai_module/main.py`:
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Apply to endpoints
@app.post("/chat")
@limiter.limit("10/minute")  # 10 requests per minute
async def chat_endpoint(request: Request, ...):
    ...
```

### Structured Logging

Update `ai_module/main.py`:
```python
import logging
import json
from datetime import datetime

# Configure JSON logging
class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_obj = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName
        }
        return json.dumps(log_obj)

handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
logging.basicConfig(level=logging.INFO, handlers=[handler])
logger = logging.getLogger(__name__)

# Use in endpoints
@app.post("/chat")
async def chat_endpoint(...):
    logger.info(f"Chat request received: {request.question[:50]}")
    ...
```

---

## Monitoring Setup

### Health Check Endpoint
Already implemented at `GET /` - returns:
```json
{
  "message": "RPTool AI Module is running...",
  "status": "healthy"
}
```

### Metrics to Track
1. **Request Count** by endpoint
2. **Response Time** (p50, p95, p99)
3. **Error Rate** (4xx, 5xx)
4. **OpenAI API Latency**
5. **Vector Store Query Time**

### Example with Prometheus (Optional)
```python
from prometheus_client import Counter, Histogram, make_asgi_app

# Metrics
request_count = Counter('ai_requests_total', 'Total requests', ['endpoint'])
request_duration = Histogram('ai_request_duration_seconds', 'Request duration')

# Add to FastAPI
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)
```

---

## Security Hardening

### 1. HTTPS Only (Production)
Use reverse proxy (Nginx/Traefik):
```nginx
server {
    listen 443 ssl;
    server_name ai.yourdomain.com;
    
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    location / {
        proxy_pass http://ai-module:8000;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### 2. IP Whitelisting
Update `middleware/auth.py`:
```python
ALLOWED_IPS = os.getenv("ALLOWED_IPS", "").split(",")

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host
        if ALLOWED_IPS and client_ip not in ALLOWED_IPS:
            return JSONResponse(status_code=403, content={"detail": "IP not allowed"})
        ...
```

### 3. Request Size Limits
```python
from fastapi.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["ai.yourdomain.com", "localhost"]
)

# Limit request body size
@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    if request.method == "POST":
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 10_000_000:  # 10MB
            return JSONResponse(status_code=413, content={"detail": "Request too large"})
    return await call_next(request)
```

---

## Scaling Considerations

### Horizontal Scaling
The AI module is stateless (except vector store). You can run multiple instances behind a load balancer:

```yaml
# docker-compose.yml
services:
  ai-module-1:
    build: .
    environment:
      - DATABASE_URL=postgresql://...
  
  ai-module-2:
    build: .
    environment:
      - DATABASE_URL=postgresql://...
  
  load-balancer:
    image: nginx
    ports:
      - "8000:80"
    depends_on:
      - ai-module-1
      - ai-module-2
```

### Database Connection Pooling
For high traffic, use connection pooling:
```python
# In pg_embeddings.py
import asyncpg

pool = await asyncpg.create_pool(
    dsn=self.db_url,
    min_size=5,
    max_size=20
)
```

---

## Backup & Disaster Recovery

### Vector Store Backup
```bash
# Backup PostgreSQL with vectors
pg_dump -h localhost -U user -d rptool_db > backup.sql

# Restore
psql -h localhost -U user -d rptool_db < backup.sql
```

### Configuration Backup
```bash
# Backup .env and docker-compose.yml
tar -czf ai-module-config.tar.gz .env docker-compose.yml
```

---

## Troubleshooting

### Issue: "No module named 'ai_module'"
**Solution:** Run from project root, not inside `ai_module/` directory

### Issue: "Invalid API Key" errors
**Solution:** 
1. Check `.env` has `OPENAI_API_KEY=sk-...`
2. Restart container: `docker-compose restart`

### Issue: Vector search returns no results
**Solution:**
1. Check data was ingested: Look for "Sync complete" in logs
2. Verify DATABASE_URL is set (for persistence)
3. Re-ingest data via `/ingest/*` endpoints

### Issue: Slow responses
**Solution:**
1. Check OpenAI API latency (not our issue)
2. Enable connection pooling for database
3. Add caching layer for frequent queries

---

## Final Checklist

✅ **Before Production:**
- [ ] `OPENAI_API_KEY` set and valid
- [ ] `AI_SERVICE_SECRET` generated (use `openssl rand -hex 32`)
- [ ] `DATABASE_URL` configured for persistence
- [ ] Docker containers running (`docker-compose ps`)
- [ ] Health check passes (`curl http://localhost:8000/`)
- [ ] Test ingestion with sample data
- [ ] Test chat with sample question
- [ ] Django backend can reach AI module (network test)
- [ ] API key shared with Django backend team

✅ **Production Hardening (Recommended):**
- [ ] Rate limiting enabled
- [ ] Structured logging configured
- [ ] HTTPS/SSL configured (reverse proxy)
- [ ] Monitoring/alerting set up
- [ ] Backup strategy defined

✅ **Documentation:**
- [ ] README.md reviewed
- [ ] BACKEND_INTEGRATION.md shared with Django team
- [ ] Environment variables documented
- [ ] Deployment runbook created

---

## Support & Maintenance

### Logs
```bash
# View live logs
docker-compose logs -f ai-module

# Search for errors
docker-compose logs ai-module | grep ERROR
```

### Updates
```bash
# Pull latest code
git pull

# Rebuild and restart
docker-compose up -d --build
```

### Performance Tuning
Monitor these metrics:
- Average response time (target: <2s for chat)
- OpenAI API calls per minute
- Vector store query time (target: <100ms)
- Memory usage (should be stable, not growing)

---

**The system is production-ready. Deploy with confidence.**
