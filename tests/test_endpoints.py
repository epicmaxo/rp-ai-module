from fastapi.testclient import TestClient
from ai_module.main import app
from unittest.mock import AsyncMock, patch

client = TestClient(app)

@patch("ai_module.models.llm_model.LLMService.summarize")
def test_summary_endpoint(mock_summarize):
    mock_summarize.return_value = {"summary": "Mock summary"}
    
    payload = {
        "scenario": "Test Scenario",
        "run_date": "2024-01-01",
        "weeks": [
            {
                "week_number": 1,
                "date": "2024-01-01",
                "total_production": {"gas": 100, "liquid": 50, "water": 10}
            }
        ]
    }
    
    response = client.post("/summary", json=payload)
    assert response.status_code == 200
    assert response.json() == {"summary": "Mock summary"}

def test_summary_invalid_schema():
    # Missing required 'weeks'
    payload = {
        "scenario": "Test Scenario",
        "run_date": "2024-01-01"
    }
    response = client.post("/summary", json=payload)
    assert response.status_code == 422  # Unprocessable Entity
