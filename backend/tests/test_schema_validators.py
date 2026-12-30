"""F1: shared non-blank string and bool-rejecting number types (H1, H3, H4)."""
import pytest
from pydantic import ValidationError

from app.models.schemas.criteria_defaults import CriteriaDefaultsRequest
from app.models.schemas.evaluations import CompItem, CriteriaInputs, EvaluationCreate, PropertyInputs
from app.routers.v1.attachments import ItemCreate


@pytest.mark.parametrize("make", [
    lambda s: EvaluationCreate(name=s, address="1 A St"),
    lambda s: EvaluationCreate(name="A", address=s),
    lambda s: PropertyInputs(address=s),
    lambda s: ItemCreate(label=s),
])
def test_blank_rejected_and_trimmed(make):
    with pytest.raises(ValidationError):
        make("   ")
    assert make("  x  ") is not None


def test_trimmed_value():
    assert EvaluationCreate(name="  A ", address=" B ").name == "A"
    assert ItemCreate(label=" L ").label == "L"


@pytest.mark.parametrize("cls", [CriteriaInputs, CriteriaDefaultsRequest])
@pytest.mark.parametrize("field", ["monthly_cash_flow_target", "dscr_target"])
def test_bool_rejected_numbers_kept(cls, field):
    for bad in (True, False):
        with pytest.raises(ValidationError):
            cls(**{field: bad})
    assert getattr(cls(**{field: 0}), field) == 0
    assert getattr(cls(**{field: 1.5}), field) == 1.5
    assert getattr(cls(**{field: None}), field) is None


def test_criteria_bool_over_api(client):
    from tests.test_evaluations_api import _user
    h = _user(client)
    r = client.put("/api/v1/deal-settings/criteria", headers=h, json={"monthly_cash_flow_target": True, "dscr_target": 1.2})
    assert r.status_code == 422
