"""Money and Pct reject JSON booleans but still accept ints and floats (F9)."""
import pytest
from pydantic import TypeAdapter, ValidationError

from app.models.schemas.evaluations import Money, Pct


@pytest.mark.parametrize("t", [Money, Pct])
@pytest.mark.parametrize("bad", [True, False, "5", float("nan"), float("inf")])
def test_rejects(t, bad):
    with pytest.raises(ValidationError):
        TypeAdapter(t).validate_python(bad)


@pytest.mark.parametrize("t", [Money, Pct])
def test_accepts_int_and_float(t):
    assert TypeAdapter(t).validate_python(5) == 5
    assert TypeAdapter(t).validate_python(2.5) == 2.5
    assert TypeAdapter(t).validate_json("true" and "7") == 7


@pytest.mark.parametrize("t,over", [(Money, 1e12 + 1), (Pct, 100.1), (Money, -1), (Pct, -1)])
def test_bounds_kept(t, over):
    with pytest.raises(ValidationError):
        TypeAdapter(t).validate_python(over)
