from unittest.mock import Mock, patch

import pytest

from rental_platform.services.api_client import (
    AssessmentApiClient,
    AssessmentApiConflict,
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
    client = AssessmentApiClient("http://127.0.0.1:8000")

    with patch(
        "rental_platform.services.api_client.urlopen",
        return_value=_Response({"success": True, "data": {"id": "deal-1"}, "error": None}),
    ):
        result = client.create({"address": "123 Main St", "deal_data": {}})

    assert result["id"] == "deal-1"


def test_assessment_api_conflict_raises_typed_error():
    client = AssessmentApiClient("http://127.0.0.1:8000")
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
