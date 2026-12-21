from unittest.mock import Mock, patch

import pytest

from rental_platform.services.api_client import (
    AssessmentApiClient,
    AssessmentApiConflict,
    AssessmentApiError,
    AssessmentApiUnavailable,
    AssessmentApiValidation,
)


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        import json

        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_assessment_api_create_returns_data():
    client = AssessmentApiClient("http://127.0.0.1:8000", credential="local-secret")

    with patch(
        "rental_platform.services.api_client.urlopen",
        return_value=_Response({"success": True, "data": {"id": "deal-1"}, "error": None}),
    ):
        result = client.create({"address": "123 Main St", "deal_data": {}})

    assert result["id"] == "deal-1"


def test_import_sends_canonical_source_path(tmp_path):
    import json
    client = AssessmentApiClient(credential="local-secret")
    with patch("rental_platform.services.api_client.urlopen",
               return_value=_Response({"success": True, "data": {}, "error": None})) as request:
        client.import_deals([], source_path=str(tmp_path / "deals.json"))
    assert json.loads(request.call_args.args[0].data)["source_path"] == str(tmp_path / "deals.json")


def test_assessment_api_conflict_raises_typed_error():
    client = AssessmentApiClient("http://127.0.0.1:8000", credential="local-secret")
    response = Mock()
    response.status = 409
    response.read.return_value = b'{"success":false,"data":null,"error":{"code":"REVISION_CONFLICT"}}'

    with patch(
        "rental_platform.services.api_client.urlopen",
        side_effect=__import__("urllib.error").error.HTTPError(
            "http://127.0.0.1:8000/api/v1/deals/deal-1",
            409,
            "Conflict",
            {},
            response,
        ),
    ):
        with pytest.raises(AssessmentApiConflict):
            client.update("deal-1", 1, {"deal_data": {}})


def test_assessment_api_history_methods_use_versioned_routes_and_pagination():
    client = AssessmentApiClient("http://127.0.0.1:8000", credential="local-secret")
    response = _Response({"success": True, "data": {"items": []}, "error": None})
    with patch(
        "rental_platform.services.api_client.urlopen",
        return_value=response,
    ) as urlopen_mock:
        client.save_analysis(
            "deal/1",
            expected_revision=3,
            operation_id="analysis-op",
            payload={"schema_version": 1, "inputs": {}},
        )
        client.list_analyses("deal/1", limit=20, offset=40)
        client.get_analysis("deal/1", "snapshot-1")
        client.update_status(
            "deal/1",
            "closed",
            expected_revision=3,
            operation_id="status-op",
        )
        client.list_activity(limit=10, offset=5)
        client.import_deals([{"legacy_id": "old-1", "record": {"id": "old-1"}}])

    requests = [call.args[0] for call in urlopen_mock.call_args_list]
    assert requests[0].full_url.endswith("/api/v1/deals/deal%2F1/analyses")
    assert requests[0].method == "POST"
    assert requests[0].headers["X-rental-local-credential"] == "local-secret"
    assert requests[1].full_url.endswith(
        "/api/v1/deals/deal%2F1/analyses?limit=20&offset=40"
    )
    assert requests[2].full_url.endswith(
        "/api/v1/deals/deal%2F1/analyses/snapshot-1"
    )
    assert requests[3].method == "PATCH"
    assert requests[4].full_url.endswith("/api/v1/activity?limit=10&offset=5")
    assert requests[5].full_url.endswith("/api/v1/deals/import")


def test_assessment_api_maps_timeout_and_http_errors_to_typed_errors():
    client = AssessmentApiClient("http://127.0.0.1:8000", credential="local-secret", timeout=0.25)
    with patch(
        "rental_platform.services.api_client.urlopen",
        side_effect=TimeoutError("timed out"),
    ):
        with pytest.raises(AssessmentApiUnavailable):
            client.list_activity()

    response = Mock()
    response.read.return_value = b'{"success":false,"error":{"code":"VALIDATION_ERROR"}}'
    with patch(
        "rental_platform.services.api_client.urlopen",
        side_effect=__import__("urllib.error").error.HTTPError(
            "http://127.0.0.1:8000/api/v1/deals/import",
            422,
            "Unprocessable Entity",
            {},
            response,
        ),
    ):
        with pytest.raises(AssessmentApiValidation):
            client.import_deals([])

    response = Mock()
    response.read.return_value = b'{"success":false,"error":{"code":"HTTP_404"}}'
    with patch(
        "rental_platform.services.api_client.urlopen",
        side_effect=__import__("urllib.error").error.HTTPError(
            "http://127.0.0.1:8000/api/v1/activity",
            404,
            "Not Found",
            {},
            response,
        ),
    ):
        with pytest.raises(AssessmentApiError) as error:
            client.list_activity()
        assert not isinstance(error.value, AssessmentApiUnavailable)
