import pytest
from ai_module.schemas.geo import Block, Well
from ai_module.schemas.solver import SolverOutput
from pydantic import ValidationError

def test_well_validation():
    # Valid well
    w = Well(id="W-1", status="active", type_curve="TC-1")
    assert w.id == "W-1"

    # Invalid status
    with pytest.raises(ValidationError):
        Well(id="W-2", status="exploding", type_curve="TC-1")

def test_solver_validation():
    # Valid solver
    data = {
        "scenario": "S1",
        "run_date": "2024-01-01",
        "weeks": [
            {
                "week_number": 1, 
                "date": "2024-01-01", 
                "total_production": {"gas": 100.0, "liquid": 10.0, "water": 5.0}
            }
        ]
    }
    s = SolverOutput(**data)
    assert s.scenario == "S1"
    assert s.weeks[0].total_production.gas == 100.0

    # Missing field
    data["weeks"][0].pop("total_production")
    with pytest.raises(ValidationError):
        SolverOutput(**data)
