# Frontend Data Specification: AI Graph Analysis

> [!IMPORTANT]
> The AI is a "Garbage In, Garbage Out" system. If the Frontend sends Cumulative (Total) data for a Rate (Daily) graph, the AI will incorrectly report a "Continuous Increase". The Frontend **MUST** pre-process the data before sending it to `/analyze/graph`.

## 1. The Core Requirement: Rate vs Cumulative
The most critical fix required on the Frontend is sending the **correct data shape** for the **correct label**.

| Graph Type | Y-Axis Label | Data Format Required | WRONG Format (Do Not Send) |
| :--- | :--- | :--- | :--- |
| **Gas Rate** | `MMSCFD` | **Daily/Weekly Values** (e.g., 10, 12, 10, 5) | Cumulative Total (10, 22, 32, 37) |
| **Oil Rate** | `BOPD` | **Daily/Weekly Values** | Cumulative Total |
| **Water Rate** | `BWPD` | **Daily/Weekly Values** | Cumulative Total |
| **Cumulative** | `MMscf (Total)` | **Cumulative Values** | Daily Values |

### The "Golden Rule"
**If the user is looking at a "Rate" graph (Up and Down bumps), the JSON `data` array must contain the values that make those bumps.** Do not send the "running total" properties.

---

## 2. API Payload Structure
**Endpoint**: `POST /analyze/graph`

### JSON Schema
```json
{
  "user_id": "uuid-string",
  "session_id": "uuid-string",
  "graph_context": {
    "graph_id": "gas-rate-chart",
    "graph_description": "Gas Production Rate (MMSCFD)",  // <--- CRITICAL: Must be unique per graph
    "x_axis_label": "Date",
    "y_axis_label": "MMSCFD"
  },
  "data": [
    { "date": "2024-01-01", "value": 10.5 },
    { "date": "2024-01-02", "value": 10.8 },
    { "date": "2024-01-03", "value": 11.2 },
    // ... Must match the VISUAL shape (Humps/Peaks, not just a line going up)
  ],
  "message": "Analyze the decline trend." // Optional user query
}
```

---

## 3. Critical Fix: Stale Data Prevention
**Problem**: The user clicks "Gas", then "Water", but the AI analyzes "Gas" again.
**Cause**: The Frontend `data` state is not updating fast enough before the API call is fired.

### Use this React/Frontend Pattern:
```javascript
// BAD ❌
const analyzeGraph = () => {
    // Current state might be old
    api.post('/graph', { data: currentGraphData }); 
}

// GOOD ✅
const analyzeGraph = (specificData, specificTitle) => {
    // Pass the EXACT data being clicked explicitly
    api.post('/graph', { 
        data: specificData,
        graph_context: { 
            graph_description: specificTitle 
        } 
    });
}
```

## 4. Checklist for Frontend Dev
- [ ] **Data Check**: logic to ensure `MMSCFD` graphs send `daily_gas` array, NOT `cumulative_gas` array.
- [ ] **Key/Value**: Map your chaotic keys (`gas_rate`, `q_gas`, `val`) to a clean `value` key if possible, OR ensure consistent naming.
- [ ] **State**: Verify that clicking Graph B *immediately* sends Graph B's title in `graph_description`.
