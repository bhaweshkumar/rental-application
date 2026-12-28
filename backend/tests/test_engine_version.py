from app.services.evaluation_service import ENGINE_VERSION


def test_engine_version():
    assert ENGINE_VERSION == "2026.12.11"
