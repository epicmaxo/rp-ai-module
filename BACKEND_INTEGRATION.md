# Django Backend Integration Requirements

## What You Need to Send to the AI Module

This document explains what JSON data your Django backend must send to the AI Module for it to work correctly.

---

## Critical Rules

### ✅ DO:
- Send **valid JSON** (use `json.dumps()` to ensure correctness)
- Include **all required fields** (marked below)
- Add **metadata** to every payload (scenario name, timestamps, IDs)
- Send data **immediately after events** (solver completes, graph created)

### ❌ DON'T:
- Send malformed JSON (AI will reject it)
- Skip required fields (validation will fail)
- Send data without metadata (AI won't know what it is)
- Send partial/incomplete data

---

## 1. When Solver Run Completes

### Send To: `POST http://ai-module:8000/ingest/solver`

### What to Send:
```json
{
  "scenario": "Base Case 2025",
  "run_date": "2025-01-15T10:30:00Z",
  "weeks": [
    {
      "week_number": 1,
      "date": "2025-01-01",
      "total_production": {
        "gas": 450.5,
        "water": 15.2
      },
      "constraints_hit": ["Water_Limit"],
      "well_activations": ["W-101", "W-102"]
    }
  ]
}
```

### Required Fields:
- `scenario` (string) - Name of the plan
- `run_date` (ISO date) - When solver ran
- `weeks` (array) - All weeks from solver
  - `week_number` (integer)
  - `date` (ISO date)
  - `total_production.gas` (number in MMSCFD)
  - `constraints_hit` (array of strings) - Empty array if none
  - `well_activations` (array of strings) - Empty array if none

### Metadata Stored:
The AI saves: scenario name, week numbers, constraint names, well IDs

### Python Example:
```python
import requests
from django.conf import settings

def send_solver_to_ai(scenario_id):
    solver_data = {
        "scenario": scenario.name,
        "run_date": timezone.now().isoformat(),
        "weeks": [
            {
                "week_number": week.number,
                "date": week.date.isoformat(),
                "total_production": {
                    "gas": week.gas_mmscfd,
                    "water": week.water_mbpd
                },
                "constraints_hit": week.constraints or [],
                "well_activations": week.wells_added or []
            }
            for week in scenario.weeks.all()
        ]
    }
    
    response = requests.post(
        f"{settings.AI_MODULE_URL}/ingest/solver",
        headers={
            "X-API-KEY": settings.AI_SERVICE_SECRET,
            "Content-Type": "application/json"
        },
        json=solver_data
    )
    
    if response.status_code != 200:
        raise Exception(f"AI ingestion failed: {response.text}")
```

---

## 2. When Graph is Created

### Send To: `POST http://ai-module:8000/ingest/graph`

### What to Send:
```json
{
  "title": "Gas Production Forecast",
  "type": "line",
  "metadata": {
    "scenario": "Base Case 2025",
    "unit": "MMSCFD"
  },
  "data": [
    {"x": 1, "y": 450.5},
    {"x": 2, "y": 475.8}
  ],
  "annotations": [
    {"x": 52, "label": "Target Reached"}
  ]
}
```

### Required Fields:
- `title` (string) - Graph name
- `type` (string) - "line", "bar", or "area"
- `metadata.scenario` (string) - Links to solver run
- `data` (array) - Data points
  - `x` (number) - Week number or date
  - `y` (number) - Production value
- `annotations` (array) - Key events (can be empty)

### Metadata Stored:
The AI saves: title, scenario link, annotation labels, trend data

### Python Example:
```python
def send_graph_to_ai(graph_id):
    graph = Graph.objects.get(id=graph_id)
    
    graph_data = {
        "title": graph.title,
        "type": "line",
        "metadata": {
            "scenario": graph.scenario.name,
            "unit": "MMSCFD"
        },
        "data": [
            {"x": point.week, "y": point.value}
            for point in graph.datapoints.all()
        ],
        "annotations": [
            {"x": ann.week, "label": ann.text}
            for ann in graph.annotations.all()
        ]
    }
    
    requests.post(
        f"{settings.AI_MODULE_URL}/ingest/graph",
        headers={"X-API-KEY": settings.AI_SERVICE_SECRET},
        json=graph_data
    )
```

---

## 3. When GCP Configuration Changes

### Send To: `POST http://ai-module:8000/ingest/metadata`

### What to Send:
```json
{
  "blocks": [
    {
      "block_id": "GCP-01",
      "formation": "Tight Gas A",
      "target_gas_rate": 200.0,
      "wells": [
        {
          "id": "W-101",
          "status": "active",
          "type_curve": "TC-Optimistic"
        }
      ]
    }
  ],
  "central_capacity": {
    "gas_limit": 500.0,
    "water_limit": 100.0
  }
}
```

### Required Fields:
- `blocks` (array) - All GCPs
  - `block_id` (string)
  - `target_gas_rate` (number)
  - `wells` (array)
    - `id` (string)
    - `status` (string) - "active", "inactive", or "planned"
- `central_capacity` (object)
  - `gas_limit` (number)
  - `water_limit` (number)

### Metadata Stored:
The AI saves: GCP IDs, well IDs, targets, limits

---

## 4. Authentication

### Every Request Must Include:
```
X-API-KEY: your-secret-key-here
Content-Type: application/json
```

### Get the Secret:
1. AI Module team provides `AI_SERVICE_SECRET`
2. Add to Django settings: `AI_SERVICE_SECRET = "..."`
3. Use in all requests

---

## 5. What Happens to Your Data

### Step 1: Validation
AI checks JSON against strict schemas. Invalid JSON is rejected immediately.

### Step 2: Chunking
AI breaks your data into searchable pieces:
- "Week 12: Gas=450, Constraints: Water_Limit"
- "GCP-01 targets 200 MMSCFD"
- "Well W-101 is active"

### Step 3: Vectorization
AI converts text to numbers (embeddings) for fast search.

### Step 4: Storage
AI saves to PostgreSQL with pgvector extension.

### Step 5: Ready for Questions
When user asks "Why did production drop?", AI searches these chunks and finds relevant data.

---

## 6. Testing Your Integration

### Test 1: Send Sample Solver Data
```bash
curl -X POST http://localhost:8000/ingest/solver \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{
    "scenario": "Test",
    "run_date": "2025-01-01T00:00:00Z",
    "weeks": [
      {
        "week_number": 1,
        "date": "2025-01-01",
        "total_production": {"gas": 100},
        "constraints_hit": [],
        "well_activations": []
      }
    ]
  }'
```

Expected response:
```json
{"status": "accepted", "message": "Solver data queued for indexing."}
```

### Test 2: Ask a Question
```bash
curl -X POST http://localhost:8000/chat \
  -H "X-API-KEY: your-secret" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the production in Week 1?"}'
```

Expected: AI should mention "100 MMSCFD" from your test data.

---

## 7. Common Mistakes

### ❌ Sending Invalid JSON
```json
{
  "scenario": "Test",
  "weeks": [
    {
      "week_number": "1",  // ❌ Should be integer, not string
      "total_production": {"gas": null}  // ❌ Should be number
    }
  ]
}
```

### ✅ Correct JSON
```json
{
  "scenario": "Test",
  "weeks": [
    {
      "week_number": 1,
      "total_production": {"gas": 100.0}
    }
  ]
}
```

### ❌ Missing Metadata
```json
{
  "weeks": [...]  // ❌ No scenario name
}
```

### ✅ With Metadata
```json
{
  "scenario": "Base Case 2025",  // ✅ Scenario name included
  "run_date": "2025-01-15T10:30:00Z",  // ✅ Timestamp included
  "weeks": [...]
}
```

---

## 8. Checklist for Your Team

- [ ] Add `AI_SERVICE_SECRET` to Django settings
- [ ] Create function to send solver results after run completes
- [ ] Create function to send graph data when graph is created
- [ ] Test with sample data (use curl examples above)
- [ ] Verify AI responds to questions about your test data
- [ ] Handle errors (log if AI returns non-200 status)
- [ ] Deploy to production

---

## Summary

**What you send:** Valid JSON with solver results, graphs, and GCP metadata
**When you send:** Immediately after solver completes or graph is created
**Where you send:** `POST /ingest/solver`, `/ingest/graph`, `/ingest/metadata`
**What AI does:** Stores it in searchable database, uses it to answer questions

**The AI is ready. Just send valid JSON with metadata and it will work.**
