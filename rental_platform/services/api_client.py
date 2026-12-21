"""Small standard-library client for the local FastAPI assessment API."""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class AssessmentApiError(Exception):
    pass


class AssessmentApiUnavailable(AssessmentApiError):
    pass


class AssessmentApiConflict(AssessmentApiError):
    pass


class AssessmentApiValidation(AssessmentApiError):
    pass


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def urlopen(request, *, timeout):
    """Make local requests without forwarding credentials via proxies or redirects."""
    return build_opener(ProxyHandler({}), _RejectRedirects()).open(request, timeout=timeout)


class AssessmentApiClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        credential: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        parsed = urlsplit(base_url)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise AssessmentApiError("Assessment API must use a local HTTP address.")
        self.base_url = base_url.rstrip("/")
        self.credential = credential
        self.timeout = timeout

    @classmethod
    def from_local_environment(cls) -> "AssessmentApiClient":
        path = os.environ.get("LOCAL_CREDENTIAL_PATH", "")
        try:
            if not path:
                raise OSError
            credential_path = Path(path)
            if credential_path.stat().st_mode & 0o077:
                raise OSError
            credential = credential_path.read_text(encoding="utf-8").strip()
            if not credential:
                raise OSError
        except (OSError, UnicodeError):
            raise AssessmentApiError(
                "Local credential unavailable or permissions unsafe; configure a private credential file."
            ) from None
        return cls(credential=credential)

    def _request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
    ) -> dict:
        if not self.credential or not self.credential.strip():
            raise AssessmentApiError("Local credential not configured; configure it before retrying.")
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
            if exc.code == 409:
                raise AssessmentApiConflict(
                    "The saved revision changed or this operation conflicts; reload before retrying."
                ) from None
            if exc.code in {422, 400}:
                raise AssessmentApiValidation("Request rejected; check the inputs and retry.") from None
            raise AssessmentApiError("Assessment API rejected the request; check configuration.") from None
        except (URLError, TimeoutError, OSError):
            raise AssessmentApiUnavailable("Assessment API is unavailable; retry when it is running.") from None
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
            raise AssessmentApiError("Assessment API returned an invalid response; retry.") from None

        if not isinstance(body, dict) or body.get("success") is not True or "data" not in body:
            raise AssessmentApiError("Assessment API returned an invalid response; retry.")
        return body["data"]

    def list(self) -> list[dict]:
        return self._request("GET", "/deals")

    def local_source(self) -> dict:
        return self._request("GET", "/deals/local-source")

    def list_deals_page(
        self, *, limit: int = 100, offset: int = 0, snapshot: str | None = None,
    ) -> dict:
        params = {"limit": limit, "offset": offset}
        if snapshot is not None:
            params["snapshot"] = snapshot
        return self._request("GET", f"/deals/portfolio?{urlencode(params)}")

    def get(self, deal_id: str) -> dict:
        return self._request("GET", f"/deals/{deal_id}")

    def create(self, payload: dict) -> dict:
        return self._request("POST", "/deals", payload)

    def create_with_analysis(self, payload: dict) -> dict:
        return self._request("POST", "/deals/with-analysis", payload)

    def save_revision_analysis(self, deal_id: str, payload: dict) -> dict:
        return self._request(
            "POST", f"/deals/{quote(deal_id, safe='')}/revision-analysis", payload
        )

    def list_decisions(self, deal_id: str) -> list[dict]:
        return self._request("GET", f"/deals/{quote(deal_id, safe='')}/verdicts")

    def update(self, deal_id: str, expected_revision: int, payload: dict) -> dict:
        body = {"expected_revision": expected_revision, **payload}
        return self._request("PUT", f"/deals/{deal_id}", body)

    def archive(self, deal_id: str) -> dict:
        return self._request("POST", f"/deals/{deal_id}/archive")

    def record_decision(self, deal_id: str, payload: dict) -> dict:
        return self._request(
            "POST", f"/deals/{quote(deal_id, safe='')}/decisions", payload
        )

    def save_analysis(
        self,
        deal_id: str,
        *,
        expected_revision: int,
        operation_id: str,
        payload: dict,
    ) -> dict:
        return self._request(
            "POST",
            f"/deals/{quote(deal_id, safe='')}/analyses",
            {
                "expected_revision": expected_revision,
                "operation_id": operation_id,
                "payload": payload,
            },
        )

    def list_analyses(
        self,
        deal_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> dict:
        query = urlencode({"limit": limit, "offset": offset})
        return self._request(
            "GET",
            f"/deals/{quote(deal_id, safe='')}/analyses?{query}",
        )

    def get_analysis(self, deal_id: str, snapshot_id: str) -> dict:
        return self._request(
            "GET",
            f"/deals/{quote(deal_id, safe='')}/analyses/"
            f"{quote(snapshot_id, safe='')}",
        )

    def update_status(
        self,
        deal_id: str,
        status: str,
        *,
        expected_revision: int,
        operation_id: str,
    ) -> dict:
        return self._request(
            "PATCH",
            f"/deals/{quote(deal_id, safe='')}/status",
            {
                "status": status,
                "expected_revision": expected_revision,
                "operation_id": operation_id,
            },
        )

    def list_activity(self, *, limit: int = 100, offset: int = 0) -> dict:
        query = urlencode({"limit": limit, "offset": offset})
        return self._request("GET", f"/activity?{query}")

    def import_deals(self, records: list[dict], *, source_path: str | None = None) -> dict:
        payload: dict[str, list[dict] | str] = {"records": records}
        if source_path is not None:
            payload["source_path"] = source_path
        return self._request("POST", "/deals/import", payload)

    def list_legacy_mappings(
        self, *, limit: int = 100, offset: int = 0, snapshot: str | None = None,
    ) -> dict:
        params = {"limit": limit, "offset": offset}
        if snapshot is not None:
            params["snapshot"] = snapshot
        return self._request("GET", f"/deals/legacy-mappings?{urlencode(params)}")
