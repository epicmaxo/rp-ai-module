# Backend Integration Guide: AI Module Endpoints

## Quick Reference

Your Django backend needs to send data to **4 main endpoints**:

| Endpoint | When to Call | What to Send |
|----------|-------------|--------------|
| `POST /ingest/solver` | After solver run completes | Solver results with weekly production data |
| `POST /ingest/graph` | When graph is created/updated | Graph definition with data points |
| `POST /ingest/metadata` | When GCP/Block config changes | Block/well configuration |
| `POST /context/update` | When user navigates pages | User's current page/scenario/graph context |

---

## 1. Solver Results Ingestion

### Endpoint
```
POST http://ai-module:8000/ingest/solver
```

### When to Call
- **Immediately after** solver run completes successfully
- Call from your solver completion handler/signal

### Required Headers
```
X-API-KEY: your-secret-key
Content-Type: application/json
```

### Required JSON Structure
```json
{
  "scenario": "Draft - Q2 Update",
  "run_date": "2025-04-01T10:30:00Z",
  "weeks": [
    {
      "week_number": 0,
      "date": "2025-04-01",
      
      "scenario": {
        "gas": {
          "capacity": 400.0,
          "from_primary": 50.0,
          "from_mpbs": 100.0,
          "total": 150.0
        },
        "water": { "capacity": 60.0, "from_primary": 2.0, "from_mpbs": 5.0, "total": 7.0 },
        "condensate": { "capacity": 20000.0, "from_primary": 500.0, "from_mpbs": 1200.0, "total": 1700.0 },
        "constraints": []
      },

      "gcps": [
        {
          "gcp_id": "GCP-01",
          "gas": { "capacity": 100.0, "from_primary": 20.0, "from_mpbs": 30.0, "total": 50.0 },
          "water": { "capacity": 20.0, "from_primary": 1.0, "from_mpbs": 2.0, "total": 3.0 },
          "condensate": { "capacity": 5000.0, "from_primary": 100.0, "from_mpbs": 200.0, "total": 300.0 }
        }
      ]
    }
  ]
}
```

### Field Requirements

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `scenario` | string | ✅ Yes | Scenario name/identifier |
| `run_date` | ISO datetime | ✅ Yes | When solver ran |
| `weeks` | array | ✅ Yes | Array of weekly results |
| `weeks[].week_number` | integer (>=0) | ✅ Yes | Week number (0 allowed) |
| `weeks[].date` | ISO date | ✅ Yes | Week start date |
| `weeks[].scenario` | object | ✅ Yes | Central facility stats |
| `weeks[].scenario.{gas,water,condensate}` | object | ✅ Yes | Component stats |
| `weeks[].scenario.constraints` | array | ✅ Yes | List of active constraints |
| `weeks[].gcps` | array | ⚠️ Optional | List of GCP stats |

### Django Example
```python
import requests
from django.conf import settings
from django.utils import timezone

def send_solver_results_to_ai(scenario_id):
    """Call this after solver completes successfully."""
    scenario = Scenario.objects.get(id=scenario_id)
    
    payload = {
        "scenario": scenario.name,
        "run_date": timezone.now().isoformat(),
        "weeks": [
            {
                "week_number": week.number,
                "date": week.date.isoformat(),
                "total_production": {
                    "gas": float(week.gas_mmscfd),
                    "liquid": float(week.liquid_mbpd),
                    "water": float(week.water_mbpd)
                },
                "constraints_hit": week.constraints or [],
                "well_activations": week.wells_activated or []
            }
            for week in scenario.weekly_results.all().order_by('number')
        ]
    }
    
    response = requests.post(
        f"{settings.AI_MODULE_URL}/ingest/solver",
        headers={
            "X-API-KEY": settings.AI_SERVICE_SECRET,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=10
    )
    
    if response.status_code != 200:
        # Log error but don't fail the main operation
        logger.error(f"AI ingestion failed: {response.text}")
    
    return response.json()
```

### Expected Response
```json
{
  "status": "accepted",
  "message": "Solver data queued for indexing."
}
```

---

## 2. Graph Data Ingestion

### Endpoint
```
POST http://ai-module:8000/ingest/graph
```

### When to Call
- When user creates a new graph
- When graph data is updated
- When graph annotations are added

### Required JSON Structure
```json
{
  "title": "Gas Production Forecast",
  "type": "line",
  "metadata": {
    "scenario": "Base Case 2025",
    "unit": "MMSCFD",
    "graph_id": "graph-123"
  },
  "data": [
    {"x": 1, "y": 450.5},
    {"x": 2, "y": 475.8},
    {"x": 3, "y": 490.2}
  ],
  "annotations": [
    {"x": 52, "label": "Target Reached"},
    {"x": 26, "label": "Mid-Year Review"}
  ]
}
```

### Field Requirements

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | string | ✅ Yes | Graph title |
| `type` | string | ✅ Yes | "line", "bar", or "area" |
| `metadata.scenario` | string | ✅ Yes | Links to solver scenario |
| `metadata.unit` | string | ✅ Yes | Y-axis unit (MMSCFD, MBPD, etc.) |
| `metadata.graph_id` | string | ⚠️ Recommended | Your internal graph ID |
| `data` | array | ✅ Yes | Data points |
| `data[].x` | number | ✅ Yes | X-axis value (week number or date) |
| `data[].y` | number | ✅ Yes | Y-axis value (production) |
| `annotations` | array | ⚠️ Optional | Key events/markers (can be empty) |
| `annotations[].x` | number | If present | X position |
| `annotations[].label` | string | If present | Annotation text |

### Django Example
```python
def send_graph_to_ai(graph_id):
    """Call when graph is created or updated."""
    graph = Graph.objects.get(id=graph_id)
    
    payload = {
        "title": graph.title,
        "type": graph.chart_type,  # "line", "bar", or "area"
        "metadata": {
            "scenario": graph.scenario.name,
            "unit": graph.y_axis_unit,
            "graph_id": str(graph.id)
        },
        "data": [
            {"x": point.x_value, "y": float(point.y_value)}
            for point in graph.datapoints.all().order_by('x_value')
        ],
        "annotations": [
            {"x": ann.x_position, "label": ann.text}
            for ann in graph.annotations.all()
        ]
    }
    
    response = requests.post(
        f"{settings.AI_MODULE_URL}/ingest/graph",
        headers={
            "X-API-KEY": settings.AI_SERVICE_SECRET,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=10
    )
    
    return response.json()
```

### Expected Response
```json
{
  "status": "accepted",
  "message": "Graph data queued for indexing."
}
```

---

## 3. Metadata Ingestion (Blocks/GCPs/Wells)

### Endpoint
```
POST http://ai-module:8000/ingest/metadata
```

### When to Call
- When GCP configuration is created/updated
- When block configuration changes
- When well status changes
- When target rates are modified

### Required JSON Structure
```json
{
  "blocks": [
    {
      "block_id": "GCP-01",
      "formation": "Tight Gas A",
      "target_gas_rate": 200.0,
      "target_liquid_rate": 50.0,
      "wells": [
        {
          "id": "W-101",
          "status": "active",
          "type_curve": "TC-Optimistic"
        },
        {
          "id": "W-102",
          "status": "planned",
          "type_curve": "TC-Base"
        }
      ]
    }
  ],
  "central_capacity": {
    "gas_limit": 500.0,
    "water_limit": 100.0,
    "liquid_limit": 200.0
  }
}
```

### Field Requirements

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `blocks` | array | ✅ Yes | Array of GCP/block configurations |
| `blocks[].block_id` | string | ✅ Yes | Block/GCP identifier |
| `blocks[].formation` | string | ⚠️ Recommended | Formation name |
| `blocks[].target_gas_rate` | float | ✅ Yes | Target gas rate (MMSCFD) |
| `blocks[].target_liquid_rate` | float | ⚠️ Recommended | Target liquid rate (MBPD) |
| `blocks[].wells` | array | ✅ Yes | Wells in this block |
| `blocks[].wells[].id` | string | ✅ Yes | Well identifier |
| `blocks[].wells[].status` | string | ✅ Yes | "active", "inactive", or "planned" |
| `blocks[].wells[].type_curve` | string | ⚠️ Recommended | Type curve name |
| `central_capacity` | object | ⚠️ Recommended | Central facility limits |
| `central_capacity.gas_limit` | float | If present | Max gas capacity (MMSCFD) |
| `central_capacity.water_limit` | float | If present | Max water capacity (MBPD) |

### Django Example
```python
def send_metadata_to_ai():
    """Call when GCP/Block configuration changes."""
    
    payload = {
        "blocks": [
            {
                "block_id": block.identifier,
                "formation": block.formation_name,
                "target_gas_rate": float(block.target_gas),
                "target_liquid_rate": float(block.target_liquid),
                "wells": [
                    {
                        "id": well.identifier,
                        "status": well.status,  # "active", "inactive", "planned"
                        "type_curve": well.type_curve.name if well.type_curve else None
                    }
                    for well in block.wells.all()
                ]
            }
            for block in Block.objects.all()
        ],
        "central_capacity": {
            "gas_limit": float(CentralFacility.objects.first().gas_capacity),
            "water_limit": float(CentralFacility.objects.first().water_capacity),
            "liquid_limit": float(CentralFacility.objects.first().liquid_capacity)
        }
    }
    
    response = requests.post(
        f"{settings.AI_MODULE_URL}/ingest/metadata",
        headers={
            "X-API-KEY": settings.AI_SERVICE_SECRET,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=10
    )
    
    return response.json()
```

### Expected Response
```json
{
  "status": "accepted",
  "message": "Metadata queued for indexing."
}
```

---

## 4. User Context Tracking

### Endpoint
```
POST http://ai-module:8000/context/update
```

### When to Call
- **Every time user navigates** to a different page
- When user selects a different scenario
- When user opens a graph
- When user changes filters/view

### Required JSON Structure
```json
{
  "user_id": "user-123",
  "session_id": "session-abc-456",
  "page": "graph_view",
  "scenario_id": "scenario-789",
  "graph_id": "graph-123",
  "section": "production",
  "filters": {
    "time_range": "Q1",
    "well_type": "active"
  },
  "timestamp": "2025-01-15T10:30:00Z"
}
```

### Field Requirements

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | ✅ Yes | Your user identifier |
| `session_id` | string | ✅ Yes | Browser session ID |
| `page` | string | ✅ Yes | Current page: "graph_view", "scenario_list", "solver_results", etc. |
| `scenario_id` | string | ⚠️ If applicable | Current scenario being viewed |
| `graph_id` | string | ⚠️ If applicable | Current graph being viewed |
| `section` | string | ⚠️ Optional | Page section: "production", "constraints", "wells" |
| `filters` | object | ⚠️ Optional | Any active filters |
| `timestamp` | ISO datetime | ⚠️ Auto-added | When context changed (AI adds if missing) |

### Frontend JavaScript Example
```javascript
// Call this from your frontend whenever user navigates
async function updateUserContext(contextData) {
  await fetch(`${AI_MODULE_URL}/context/update`, {
    method: 'POST',
    headers: {
      'X-API-KEY': AI_SERVICE_SECRET,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      user_id: getCurrentUserId(),
      session_id: getSessionId(),
      page: contextData.page,
      scenario_id: contextData.scenarioId,
      graph_id: contextData.graphId,
      section: contextData.section,
      filters: contextData.filters
    })
  });
}

// Example usage
// When user navigates to graph view
updateUserContext({
  page: 'graph_view',
  scenarioId: 'scenario-123',
  graphId: 'graph-456',
  section: 'production'
});

// When user navigates to scenario list
updateUserContext({
  page: 'scenario_list'
});
```

### Django Middleware Example
```python
class AIContextMiddleware:
    """Automatically track user context on page views."""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Send context update after successful page load
        if request.user.is_authenticated and response.status_code == 200:
            self.update_ai_context(request)
        
        return response
    
    def update_ai_context(self, request):
        context_data = {
            "user_id": str(request.user.id),
            "session_id": request.session.session_key,
            "page": self.get_page_name(request.path),
            "scenario_id": request.GET.get('scenario_id'),
            "graph_id": request.GET.get('graph_id'),
            "section": request.GET.get('section'),
            "filters": dict(request.GET) if request.GET else None
        }
        
        # Send asynchronously (don't block page load)
        threading.Thread(
            target=self.send_context_update,
            args=(context_data,)
        ).start()
    
    def send_context_update(self, context_data):
        try:
            requests.post(
                f"{settings.AI_MODULE_URL}/context/update",
                headers={
                    "X-API-KEY": settings.AI_SERVICE_SECRET,
                    "Content-Type": "application/json"
                },
                json=context_data,
                timeout=5
            )
        except Exception as e:
            logger.warning(f"Failed to update AI context: {e}")
```

### Expected Response
```json
{
  "status": "accepted",
  "message": "Context updated for user user-123",
  "context": {
    "page": "graph_view",
    "scenario_id": "scenario-789",
    "graph_id": "graph-123"
  }
}
```

---

## Authentication

### All Requests Must Include

```
X-API-KEY: your-secret-key-here
Content-Type: application/json
```

### Setup in Django Settings
```python
# settings.py
AI_MODULE_URL = os.getenv('AI_MODULE_URL', 'http://localhost:8000')
AI_SERVICE_SECRET = os.getenv('AI_SERVICE_SECRET', 'your-secret-key')
```

### Environment Variables
```bash
# .env
AI_MODULE_URL=https://your-ai-module.onrender.com
AI_SERVICE_SECRET=your-secret-key-from-ai-team
```

---

## Integration Checklist

### Setup
- [ ] Add `AI_MODULE_URL` to Django settings
- [ ] Add `AI_SERVICE_SECRET` to environment variables
- [ ] Install `requests` library (`pip install requests`)

### Solver Integration
- [ ] Create function to send solver results
- [ ] Call function after solver completes successfully
- [ ] Add error handling (log failures, don't block main flow)
- [ ] Test with sample scenario

### Graph Integration
- [ ] Create function to send graph data
- [ ] Call when graph is created
- [ ] Call when graph is updated
- [ ] Test with sample graph

### Metadata Integration
- [ ] Create function to send GCP/block metadata
- [ ] Call when configuration changes
- [ ] Test with sample blocks

### Context Tracking
- [ ] Add frontend JavaScript to track page navigation
- [ ] OR add Django middleware to auto-track
- [ ] Send scenario_id when viewing scenarios
- [ ] Send graph_id when viewing graphs
- [ ] Test navigation tracking

### Testing
- [ ] Test each endpoint with curl/Postman
- [ ] Verify AI responds to questions about your data
- [ ] Check error handling (what happens if AI is down?)
- [ ] Load test (can handle multiple concurrent requests?)

---

## Testing Your Integration

### Test 1: Solver Ingestion
```bash
curl -X POST http://localhost:8000/ingest/solver \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{
    "scenario": "Test Scenario",
    "run_date": "2025-01-01T00:00:00Z",
    "weeks": [
      {
        "week_number": 1,
        "date": "2025-01-01",
        "total_production": {"gas": 100.0, "liquid": 20.0, "water": 5.0},
        "constraints_hit": [],
        "well_activations": ["W-101"]
      }
    ]
  }'
```

### Test 2: Graph Ingestion
```bash
curl -X POST http://localhost:8000/ingest/graph \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Graph",
    "type": "line",
    "metadata": {"scenario": "Test Scenario", "unit": "MMSCFD"},
    "data": [{"x": 1, "y": 100}, {"x": 2, "y": 105}],
    "annotations": []
  }'
```

### Test 3: Context Update
```bash
curl -X POST http://localhost:8000/context/update \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "session_id": "test-session",
    "page": "graph_view",
    "scenario_id": "Test Scenario"
  }'
```

### Test 4: Ask AI About Your Data
```bash
curl -X POST http://localhost:8000/chat \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the gas production in week 1?"}'
```

Expected: AI should mention "100 MMSCFD" from your test data.

---

## Error Handling

### Handle AI Module Downtime
```python
def send_to_ai_safe(endpoint, payload):
    """Safely send data to AI module without blocking main operation."""
    try:
        response = requests.post(
            f"{settings.AI_MODULE_URL}{endpoint}",
            headers={
                "X-API-KEY": settings.AI_SERVICE_SECRET,
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=10  # Don't wait forever
        )
        
        if response.status_code != 200:
            logger.error(f"AI ingestion failed: {response.text}")
            return False
        
        return True
    except requests.exceptions.Timeout:
        logger.warning("AI module timeout - data not indexed")
        return False
    except requests.exceptions.ConnectionError:
        logger.warning("AI module unavailable - data not indexed")
        return False
    except Exception as e:
        logger.error(f"Unexpected AI error: {e}")
        return False
```

### Retry Logic (Optional)
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def send_to_ai_with_retry(endpoint, payload):
    """Retry failed AI requests up to 3 times."""
    response = requests.post(
        f"{settings.AI_MODULE_URL}{endpoint}",
        headers={
            "X-API-KEY": settings.AI_SERVICE_SECRET,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=10
    )
    response.raise_for_status()
    return response.json()
```

---

## Summary

### What You Need to Send

1. **Solver Results** → `/ingest/solver` (after solver completes)
2. **Graph Data** → `/ingest/graph` (when graph created/updated)
3. **GCP/Block Metadata** → `/ingest/metadata` (when config changes)
4. **User Context** → `/context/update` (on every page navigation)

### Critical Rules

✅ **DO:**
- Send valid JSON (use `json.dumps()` or `requests.json=`)
- Include all required fields
- Add metadata (scenario names, IDs, timestamps)
- Handle errors gracefully (log but don't fail)
- Send data immediately after events

❌ **DON'T:**
- Send malformed JSON
- Skip required fields
- Block main operations waiting for AI
- Send partial/incomplete data
- Forget authentication headers

### Need Help?

- Check `BACKEND_INTEGRATION.md` for detailed examples
- Test endpoints with curl before integrating
- Monitor AI module logs for ingestion errors
- Contact AI team if responses are incorrect
