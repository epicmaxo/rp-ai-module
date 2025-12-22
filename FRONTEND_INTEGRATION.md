# Frontend Integration Guide: Context Tracking System

## Overview
The AI Module needs to know **what the user is currently viewing** to provide relevant, context-aware responses. This document explains how to integrate real-time context tracking into your frontend.

---

## Why This Matters

**Without Context:**
- User is viewing "Gas Production Graph for Scenario A"
- User asks: "Why is this dropping?"
- AI doesn't know what "this" refers to ❌

**With Context:**
- Frontend tells AI: User is on `graph_view`, viewing `gas_production_2025`, scenario `scenario_001`
- User asks: "Why is this dropping?"
- AI knows exactly which graph and responds with specific data ✅

---

## Implementation Steps

### Step 1: Generate Session ID (On Login)

```javascript
// When user logs in or app loads
const sessionId = crypto.randomUUID(); // or use your existing session system
sessionStorage.setItem('ai_session_id', sessionId);
```

---

### Step 2: Send Context Updates (On Navigation)

**When to send:**
- User navigates to a new page
- User opens a graph
- User selects a different scenario
- User applies filters

**Endpoint:** `POST https://rp-ai-module.onrender.com/context/update`

**Example: User Opens Graph Page**

```javascript
// React example
import { useEffect } from 'react';

function GraphView({ graphId, scenarioId }) {
  const userId = getCurrentUser().id;
  const sessionId = sessionStorage.getItem('ai_session_id');
  
  useEffect(() => {
    // Send context update when component mounts
    fetch('https://rp-ai-module.onrender.com/context/update', {
      method: 'POST',
      headers: {
        'X-API-KEY': process.env.REACT_APP_AI_API_KEY,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: userId,
        session_id: sessionId,
        page: 'graph_view',
        scenario_id: scenarioId,
        graph_id: graphId,
        section: 'production',
        filters: {
          time_range: '2025-2030',
          gcp: 'GCP-01'
        }
      })
    });
  }, [graphId, scenarioId]); // Re-send when graph or scenario changes
  
  return <div>...graph rendering...</div>;
}
```

---

### Step 3: Send Context with Chat Messages

**Endpoint:** `POST https://rp-ai-module.onrender.com/chat/contextual`

**Example: User Asks Question**

```javascript
async function sendChatMessage(question) {
  const userId = getCurrentUser().id;
  const sessionId = sessionStorage.getItem('ai_session_id');
  const currentScenario = getActiveScenario();
  const currentGraph = getCurrentGraph();
  
  const response = await fetch('https://rp-ai-module.onrender.com/chat/contextual', {
    method: 'POST',
    headers: {
      'X-API-KEY': process.env.REACT_APP_AI_API_KEY,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      user_id: userId,
      session_id: sessionId,
      question: question,
      context: {
        user_id: userId,
        session_id: sessionId,
        page: window.location.pathname,
        scenario_id: currentScenario?.id,
        graph_id: currentGraph?.id,
        section: 'production',
        filters: getActiveFilters()
      }
    })
  });
  
  const data = await response.json();
  return data.answer;
}
```

---

## API Reference

### POST /context/update

**Purpose:** Tell the AI what the user is currently viewing

**Headers:**
```
X-API-KEY: your-secret-key
Content-Type: application/json
```

**Request Body:**
```json
{
  "user_id": "string (required)",
  "session_id": "string (required)",
  "page": "string (required)",
  "scenario_id": "string (optional)",
  "graph_id": "string (optional)",
  "section": "string (optional)",
  "filters": "object (optional)"
}
```

**Response:**
```json
{
  "status": "accepted",
  "message": "Context updated for user user_123",
  "context": {
    "page": "graph_view",
    "scenario_id": "scenario_001",
    "graph_id": "gas_production_2025"
  }
}
```

---

### POST /chat/contextual

**Purpose:** Ask AI a question with full context awareness

**Headers:**
```
X-API-KEY: your-secret-key
Content-Type: application/json
```

**Request Body:**
```json
{
  "user_id": "string (required)",
  "session_id": "string (required)",
  "question": "string (required)",
  "context": {
    "user_id": "string",
    "session_id": "string",
    "page": "string",
    "scenario_id": "string",
    "graph_id": "string",
    "section": "string",
    "filters": {}
  }
}
```

**Response:**
```json
{
  "answer": "Production is dropping in Week 12 because...",
  "context_used": {
    "page": "graph_view",
    "scenario_id": "scenario_001",
    "graph_id": "gas_production_2025"
  }
}
```

---

## Field Definitions

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `user_id` | string | Unique user identifier | `"user_123"` |
| `session_id` | string | Browser session ID | `"abc-def-ghi"` |
| `page` | string | Current page/view | `"graph_view"`, `"scenario_list"`, `"solver_results"` |
| `scenario_id` | string | Active scenario ID | `"scenario_001"` |
| `graph_id` | string | Current graph ID | `"gas_production_2025"` |
| `section` | string | Section of page | `"production"`, `"constraints"`, `"wells"` |
| `filters` | object | Active filters | `{"gcp": "GCP-01", "time_range": "2025-2030"}` |

---

## Integration Checklist

- [ ] Generate `session_id` on app load/login
- [ ] Send context update when user navigates to graph page
- [ ] Send context update when user changes scenario
- [ ] Send context update when user applies filters
- [ ] Include context in all chat requests
- [ ] Handle AI responses in chat UI
- [ ] Test with sample data

---

## Example: Complete React Integration

```javascript
// hooks/useAIContext.js
import { useEffect } from 'react';

export function useAIContext(page, scenarioId, graphId, filters) {
  const userId = getCurrentUser().id;
  const sessionId = sessionStorage.getItem('ai_session_id');
  
  useEffect(() => {
    // Send context update whenever dependencies change
    fetch('https://rp-ai-module.onrender.com/context/update', {
      method: 'POST',
      headers: {
        'X-API-KEY': process.env.REACT_APP_AI_API_KEY,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: userId,
        session_id: sessionId,
        page,
        scenario_id: scenarioId,
        graph_id: graphId,
        filters
      })
    }).catch(err => console.error('Failed to update AI context:', err));
  }, [page, scenarioId, graphId, JSON.stringify(filters)]);
}

// Usage in component
function GraphPage() {
  const { scenarioId, graphId, filters } = useAppState();
  
  // Automatically sends context updates
  useAIContext('graph_view', scenarioId, graphId, filters);
  
  return <div>...graph...</div>;
}
```

---

## Testing

### Test 1: Context Update
```bash
curl -X POST https://rp-ai-module.onrender.com/context/update \
  -H "X-API-KEY: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test_user",
    "session_id": "test_session",
    "page": "graph_view",
    "scenario_id": "scenario_001",
    "graph_id": "gas_production_2025"
  }'
```

### Test 2: Contextual Chat
```bash
curl -X POST https://rp-ai-module.onrender.com/chat/contextual \
  -H "X-API-KEY: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test_user",
    "session_id": "test_session",
    "question": "Why is production dropping?",
    "context": {
      "user_id": "test_user",
      "session_id": "test_session",
      "page": "graph_view",
      "scenario_id": "scenario_001",
      "graph_id": "gas_production_2025"
    }
  }'
```

---

## Questions?

Contact the backend team with:
- API endpoint URL
- API secret key
- Any integration issues

**The AI Module is ready to receive context updates!**
