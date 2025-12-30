# RPTool AI Module

**Production-ready AI microservice for intelligent reservoir engineering analysis**

[![Live](https://img.shields.io/badge/status-live-success)](https://rp-ai-module.onrender.com)
[![Python](https://img.shields.io/badge/python-3.11-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green)](https://fastapi.tiangolo.com)

---

## 🎯 What This Does

The RPTool AI Module is an intelligent microservice that acts as a domain expert for reservoir engineering planning. It:

- **Answers questions** about solver runs, production graphs, and scenarios
- **Detects alarms** automatically (late delivery, target missed, well exhaustion)
- **Provides context-aware responses** based on what the user is viewing
- **Explains business impact** with real-world stakes ($M consequences)
- **Stores data persistently** using vector embeddings for fast retrieval

---

## 🏗️ Architecture

```
Django Backend → Ingest API → Vector Store (PGVector)
                                    ↓
User Question → Context Tracker → Vector Search → GPT-4 + Domain Knowledge → Answer
```

**Key Components:**
- **FastAPI** - REST API framework
- **PGVector** - PostgreSQL with vector embeddings
- **OpenAI GPT-4** - Language model
- **Supabase** - Managed PostgreSQL database
- **Render** - Cloud hosting

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- OpenAI API key
- PostgreSQL with pgvector (or use Supabase)

### Local Development

```bash
# 1. Clone repository
git clone https://github.com/epicmaxo/rp-ai-module.git
cd rp-ai-module

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env and add your keys

# 4. Run server
uvicorn ai_module.main:app --reload --port 8000
```

### Docker Deployment

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env with your keys

# 2. Start services
docker-compose up -d

# 3. Verify
curl http://localhost:8000/
```

---

## 🔑 Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `OPENAI_API_KEY` | ✅ Yes | OpenAI API key | `sk-proj-...` |
| `AI_SERVICE_SECRET` | ✅ Yes | API authentication key | Generate with `openssl rand -hex 32` |
| `DATABASE_URL` | ⚠️ Recommended | PostgreSQL connection string | `postgresql://user:pass@host:5432/db` |

**Generate API Secret:**
```bash
openssl rand -hex 32
```

---

## 📡 API Endpoints

### Health Check
```bash
GET /
```

### Chat (Context-Aware)
```bash
POST /chat/contextual
{
  "user_id": "user_123",
  "session_id": "abc",
  "question": "Why did production drop?",
  "context": {
    "page": "graph_view",
    "scenario_id": "scenario_001",
    "graph_id": "gas_production_2025"
  }
}
```

### Ingest Solver Data
```bash
POST /ingest/solver
{
  "scenario": "Base Case 2025",
  "scenario_id": "scenario_001",
  "run_date": "2025-01-15T10:00:00Z",
  "weeks": [
    {
      "week_number": 1,
      "date": "2025-01-01",
      "total_production": {"gas": 450.0, "liquid": 25.0, "water": 15.0},
      "constraints_hit": ["Water_Limit"],
      "well_activations": ["W-101"]
    }
  ]
}
```

### Update User Context
```bash
POST /context/update
{
  "user_id": "user_123",
  "session_id": "abc",
  "page": "graph_view",
  "scenario_id": "scenario_001",
  "graph_id": "gas_production_2025"
}
```

**All endpoints require `X-API-KEY` header.**

---

## 🔗 Integration Guides

### For Django Backend Team
**See:** [BACKEND_INTEGRATION.md](./BACKEND_INTEGRATION.md)
- Exact JSON schemas to send
- When to push data
- Python code examples

### For Frontend Team
**See:** [FRONTEND_INTEGRATION.md](./FRONTEND_INTEGRATION.md)
- Context tracking setup
- React integration examples
- API usage guide

### For DevOps/Deployment
**See:** [RENDER_DEPLOYMENT.md](./RENDER_DEPLOYMENT.md)
- Render + Supabase setup
- Environment configuration
- Scaling guide

---

## 🧠 Domain Knowledge

The AI has expert-level knowledge of:

**Solver Logic:**   
- Week-by-week allocation process
- Priority rules (GCPs, parent wells, MPBs)
- Conflict resolution (capacity limits, constraints)

**Alarm Detection:**
- **Critical:** Target never reached, late delivery, no wells available
- **Warnings:** Short plateau, tight buffer, water/condensate limited

**Real-World Stakes:**
- Overbuilding: $50-100M+ wasted per GCP
- Underbuilding: $1-10M/month penalties
- Late delivery: Delay damages + reputation harm

---

## 📊 Performance

| Metric | Value |
|--------|-------|
| **Context update** | <100ms |
| **Data ingestion** | 1-3 seconds (background) |
| **Chat response** | 15-30 seconds (OpenAI bottleneck) |
| **Vector search** | <200ms |

**Concurrent Users:**
- ✅ 10-20 users: Works now (current setup)
- ⚠️ 50-100 users: Needs paid tiers + Redis
- ❌ 100+ users: Needs multi-instance + scaling

---

## 💰 Costs

### Current (Testing)
- Render: Free
- Supabase: Free
- OpenAI: ~$5-20/mo (pay per use)
- **Total: $5-20/mo**

### Production (100 users)
- Render: $35/mo (5 instances)
- Supabase: $25/mo (Pro)
- Redis: $5/mo
- OpenAI: $50-100/mo (Tier 2)
- **Total: $115-165/mo**

---

## 🛠️ Project Structure

```
ai_module/
├── endpoints/          # API routes
│   ├── chat.py        # Chat endpoints (legacy + contextual)
│   ├── ingest.py      # Data ingestion
│   ├── context.py     # Context tracking
│   ├── summary.py     # Solver summaries
│   └── graph.py       # Graph analysis
├── models/            # AI/ML models
│   ├── llm_model.py   # GPT-4 integration
│   ├── embeddings.py  # In-memory vector store
│   └── pg_embeddings.py # PGVector service
├── schemas/           # Pydantic data models
│   ├── solver.py      # Solver output schema
│   ├── graph.py       # Graph data schema
│   ├── context.py     # User context schema
│   └── geo.py         # GCP/Well/Block schemas
├── services/          # Business logic
│   ├── context.py     # Context manager
│   ├── context_tracker.py # User location tracking
│   └── ingestion.py   # Data ingestion service
├── prompts/           # AI prompt templates
│   ├── templates.py   # Personas & CoT templates
│   └── domain_knowledge.py # Solver expertise
├── middleware/        # HTTP middleware
│   └── auth.py        # API key authentication
└── main.py           # FastAPI application

tests/                 # Test suite
data/fixtures/         # Sample data
```

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Test specific module
pytest tests/test_endpoints.py

# Test with coverage
pytest --cov=ai_module
```

**Manual Testing:**
```bash
# Health check
curl https://rp-ai-module.onrender.com/

# Ingest data
curl -X POST https://rp-ai-module.onrender.com/ingest/solver \
  -H "X-API-KEY: your-key" \
  -H "Content-Type: application/json" \
  -d @tests/fixtures/solver_sample.json

# Ask question
curl -X POST https://rp-ai-module.onrender.com/chat/contextual \
  -H "X-API-KEY: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test",
    "session_id": "test",
    "question": "What is the production in Week 1?"
  }'
```

---

## 🔒 Security

- **API Key Authentication:** All endpoints require `X-API-KEY` header
- **HTTPS Only:** Render provides free SSL
- **Environment Variables:** Secrets stored in `.env` (not committed)
- **Input Validation:** Pydantic schemas enforce strict typing

**Best Practices:**
- Rotate `AI_SERVICE_SECRET` regularly
- Use different keys for dev/staging/prod
- Don't expose port 8000 publicly (use reverse proxy)
- Monitor API usage for abuse

---

## 📈 Scaling Guide

### For 50-100 Users
1. Add Redis for distributed context storage
2. Upgrade Render to Starter plan
3. Upgrade OpenAI to Tier 1
4. Upgrade Supabase to Pro

### For 100+ Users
1. Run 3-5 Render instances (auto-scaling)
2. Use Redis (required for multi-instance)
3. Upgrade OpenAI to Tier 2+
4. Add rate limiting per user
5. Implement request queuing (Celery)

**See [PRODUCTION_GUIDE.md](./PRODUCTION_GUIDE.md) for details.**

---

## 🐛 Troubleshooting

### "Invalid or missing API Key"
- Check `X-API-KEY` header is set
- Verify key matches `AI_SERVICE_SECRET` in `.env`

### "Network is unreachable" (Database)
- Check `DATABASE_URL` is correct
- Verify Supabase project is active
- Try connection pooler URL instead

### Slow responses (>30 seconds)
- Normal for GPT-4 with complex prompts
- OpenAI API is the bottleneck, not our code
- Consider caching frequent queries

### "No matching distribution found for pgvector"
- Update `requirements.txt` to use `pgvector` (no version pin)
- Rebuild Docker image

---

## 📚 Documentation

| Document | Purpose |
|----------|---------|
| [README.md](./README.md) | This file - complete system overview |
| [BACKEND_INTEGRATION.md](./BACKEND_INTEGRATION.md) | Django integration guide |
| [FRONTEND_INTEGRATION.md](./FRONTEND_INTEGRATION.md) | Frontend context tracking |
| [RENDER_DEPLOYMENT.md](./RENDER_DEPLOYMENT.md) | Deployment instructions |
| [PRODUCTION_GUIDE.md](./PRODUCTION_GUIDE.md) | Scaling and hardening |
| [SYSTEM_OVERVIEW.md](./SYSTEM_OVERVIEW.md) | Quick reference (WhatsApp-style) |

---

## 🌐 Live Deployment

**URL:** https://rp-ai-module.onrender.com
**Status:** ✅ Live
**API Key:** Contact backend team

**GitHub:** https://github.com/epicmaxo/rp-ai-module

---

## 🤝 Contributing

1. Create feature branch
2. Make changes
3. Run tests: `pytest`
4. Commit and push
5. Create pull request

---

## 📝 License

Proprietary - RPTool Internal Use Only

---

## 📞 Support

**Questions?** Contact:
- Backend team for API integration
- DevOps for deployment issues
- AI team for domain knowledge updates

---

**Built with ❤️ for reservoir engineers**
