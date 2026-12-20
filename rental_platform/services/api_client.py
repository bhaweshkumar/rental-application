"""Small standard-library client for the local FastAPI assessment API."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AssessmentApiError(Exception):
    pass


class AssessmentApiUnavailable(AssessmentApiError):
    pass


class AssessmentApiConflict(AssessmentApiError):
    pass


class AssessmentApiValidation(AssessmentApiError):
    pass


class AssessmentApiClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        credential: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.credential = credential
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
    ) -> dict:
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if self.credential:
            headers["X-Rental-Local-Credential"] = self.credential

        request = Request(
            f"{self.base_url}/api/v1{path}",
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except (AttributeError, json.JSONDecodeError, UnicodeDecodeError):
                body = {"error": {"code": "HTTP_ERROR"}}
            if exc.code == 409:
                raise AssessmentApiConflict(str(body.get("error") or body))
            if exc.code in {422, 400}:
                raise AssessmentApiValidation(str(body.get("error") or body))
            raise AssessmentApiError(str(body.get("error") or body))
        except (URLError, TimeoutError, OSError) as exc:
            raise AssessmentApiUnavailable("Assessment API is unavailable") from exc

        if not body.get("success"):
            raise AssessmentApiError(str(body.get("error") or "Request failed"))
        return body["data"]

    def list(self) -> list[dict]:
        return self._request("GET", "/deals")

    def get(self, deal_id: str) -> dict:
        return self._request("GET", f"/deals/{deal_id}")

    def create(self, payload: dict) -> dict:
        return self._request("POST", "/deals", payload)

    def update(self, deal_id: str, expected_revision: int, payload: dict) -> dict:
        body = {"expected_revision": expected_revision, **payload}
        return self._request("PUT", f"/deals/{deal_id}", body)

    def archive(self, deal_id: str) -> dict:
        return self._request("POST", f"/deals/{deal_id}/archive")

    def record_decision(self, deal_id: str, payload: dict) -> dict:
        return self._request("POST", f"/deals/{deal_id}/decisions", payload)
