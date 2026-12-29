"""Lease service rules independent of HTTP."""
from datetime import date

import pytest
from sqlmodel import Session, SQLModel

from app.services import lease_service as svc

TODAY = date(2026, 12, 28)


def test_days_remaining():
    assert svc.days_remaining(True, None, TODAY) is None
    assert svc.days_remaining(False, date(2026, 12, 30), TODAY) == 2
    assert svc.days_remaining(False, date(2026, 12, 1), TODAY) == 0


def test_validate_term():
    svc.validate_term(date(2026, 1, 1), None, True)
    svc.validate_term(date(2026, 1, 1), date(2026, 1, 2), False)
    for s, e, m in [(date(2026, 1, 1), date(2026, 1, 1), False), (date(2026, 1, 1), None, False), (date(2026, 1, 1), date(2026, 2, 1), True)]:
        with pytest.raises(svc.InvalidInput):
            svc.validate_term(s, e, m)
