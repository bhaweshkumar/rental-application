from rental_platform.services.market_service import get_market_assumptions


def test_market_phase_sets_vacancy_default():
    expected_rates = {
        "Recovery": 5,
        "Expansion": 5,
        "Hyper-Supply": 8,
        "Recession": 8,
    }

    for market_phase, expected_vacancy in expected_rates.items():
        assumptions = get_market_assumptions(market_phase, "Texas")

        assert assumptions.vacancy_pct == expected_vacancy
        assert assumptions.vacancy_is_override is False


def test_explicit_vacancy_override_survives_market_phase_change():
    before = get_market_assumptions("Recovery", "Texas", vacancy_override=3)
    after = get_market_assumptions("Recession", "Texas", vacancy_override=3)

    assert before.vacancy_pct == after.vacancy_pct == 3
    assert before.vacancy_is_override is True
    assert after.vacancy_is_override is True


def test_state_risk_uses_known_assumptions_and_unknown_fallback():
    texas = get_market_assumptions("Expansion", "Texas").state_risk
    california = get_market_assumptions("Expansion", "California").state_risk
    unknown = get_market_assumptions("Expansion", "Colorado").state_risk

    assert texas.risk_level == "Low Risk"
    assert california.risk_level == "High Risk"
    assert unknown.risk_level == "Unknown"
    assert unknown.as_of_date
    assert "external source" in unknown.source.lower()


def test_state_risk_assumptions_are_dated_for_supported_states():
    assumptions = get_market_assumptions("Expansion", "Indiana")

    assert assumptions.state_risk.as_of_date == "2026-12-20"
    assert assumptions.state_risk.source
