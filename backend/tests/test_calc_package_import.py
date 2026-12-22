"""The backend can import and run the framework-free calculation package."""
from rental_platform.models import VersionedAssessment
from rental_platform.services.verdict_service import evaluate_assessment


def test_backend_can_evaluate_an_assessment_with_the_calc_package():
    assessment = VersionedAssessment(
        purchase_mode="cash",
        purchase_price=200000,
        monthly_rent=2000,
        vacancy_pct=5.0,
        expense_mode="annual_total",
        annual_expenses=6000,
        closing_costs=3000,
        rent_ready_repairs=0,
    )

    result = evaluate_assessment(assessment)

    assert result.missing_fields == []
    assert result.noi.value == 2000 * 12 * 0.95 - 6000
    assert result.cap_rate.value == result.noi.value / 200000 * 100
