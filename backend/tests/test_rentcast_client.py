"""RentCast client: fixtures only, httpx.MockTransport, no live network (REQ-514 to REQ-517)."""
import httpx
import pytest

from app.services.providers.base import ProviderError
from app.services.providers.rentcast import BASE_URL, RentCastProvider

KEY = "test-key-0000"
ADDR = "1 Test Way, Nowhere, ZZ 00000"


def _provider(handler, seen=None):
    def factory(**kw):
        return httpx.Client(transport=httpx.MockTransport(handler), **kw)

    return RentCastProvider(KEY, client_factory=factory)


def _json(payload, status=200):
    return lambda request: httpx.Response(status, json=payload)


PROP = [{
    "formattedAddress": "1 Test Way, Nowhere, ZZ 00000", "propertyType": "Single Family", "bedrooms": 3,
    "bathrooms": 2.5, "squareFootage": 1800, "lotSize": 5000, "yearBuilt": 1990,
    "propertyTaxes": {"2022": {"year": 2022, "total": 2000}, "2023": {"year": 2023, "total": 2400}},
}]


def test_request_shape_and_property_mapping():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=PROP)

    r = _provider(handler).property_facts(ADDR)
    req = seen[0]
    assert req.method == "GET" and str(req.url).startswith(BASE_URL + "/properties")
    assert req.headers["X-Api-Key"] == KEY
    assert req.url.params["limit"] == "1" and req.url.params["address"] == ADDR
    assert (r.bedrooms, r.bathrooms, r.square_feet, r.year_built, r.lot_size) == (3, 2.5, 1800, 1990, 5000)
    assert (r.latest_annual_property_tax, r.tax_year) == (2400, 2023)
    assert r.source == "RentCast" and r.retrieved_at.tzinfo is not None


def test_property_missing_fields_are_null_not_zero():
    r = _provider(_json([{"formattedAddress": "x", "bedrooms": "many"}])).property_facts(ADDR)
    assert r.bedrooms is None and r.square_feet is None and r.latest_annual_property_tax is None and r.tax_year is None


def test_empty_property_array_is_not_found():
    with pytest.raises(ProviderError) as e:
        _provider(_json([])).property_facts(ADDR)
    assert e.value.code == "not_found"


def test_rent_and_value_mapping_with_comp_count():
    seen = []

    def handler(request):
        seen.append(request)
        key = "rent" if "rent" in request.url.path else "price"
        return httpx.Response(200, json={key: 1500, f"{key}RangeLow": 1300, f"{key}RangeHigh": 1700, "comparables": [{}, {}]})

    p = _provider(handler)
    rent, value = p.rent_estimate(ADDR), p.value_estimate(ADDR)
    assert seen[0].url.path == "/v1/avm/rent/long-term" and seen[1].url.path == "/v1/avm/value"
    assert all(s.url.params["compCount"] == "5" for s in seen)
    assert (rent.estimate, rent.range_low, rent.range_high, rent.comparable_count) == (1500, 1300, 1700, 2)
    assert value.estimate == 1500


def test_estimate_without_numbers_is_null():
    r = _provider(_json({"subjectProperty": {}})).value_estimate(ADDR)
    assert r.estimate is None and r.comparable_count is None


@pytest.mark.parametrize("status,code", [
    (400, "invalid_address"), (401, "auth"), (403, "forbidden_or_billing"), (404, "not_found"),
    (429, "rate_limited"), (504, "timeout"), (500, "provider_error"), (503, "provider_error"), (302, "unexpected_response"),
])
def test_status_mapping_never_forwards_body(status, code):
    secret_body = {"status": status, "error": "SECRET-BODY", "message": f"{KEY} {ADDR}"}
    with pytest.raises(ProviderError) as e:
        _provider(_json(secret_body, status)).value_estimate(ADDR)
    assert e.value.code == code
    assert "SECRET-BODY" not in str(e.value) and KEY not in str(e.value) and ADDR not in str(e.value)


@pytest.mark.parametrize("body", ["not json", {"unexpected": 1}, 5])
def test_malformed_200_is_unexpected_response(body):
    def handler(request):
        return httpx.Response(200, content=b"<html>" if body == "not json" else __import__("json").dumps(body).encode())

    with pytest.raises(ProviderError) as e:
        _provider(handler).property_facts(ADDR)
    assert e.value.code == "unexpected_response"


def test_timeout_and_network_errors_hide_details():
    def boom_timeout(request):
        raise httpx.ReadTimeout(f"{KEY} {ADDR}", request=request)

    def boom_net(request):
        raise httpx.ConnectError(f"{KEY} {ADDR}", request=request)

    for h, code in ((boom_timeout, "timeout"), (boom_net, "network")):
        with pytest.raises(ProviderError) as e:
            _provider(h).rent_estimate(ADDR)
        assert e.value.code == code
        assert KEY not in str(e.value) and ADDR not in str(e.value) and e.value.__cause__ is None


def test_check_connection_treats_200_and_404_as_key_accepted():
    # 404 on /properties means "no record for the sample address": the key was accepted.
    assert _provider(_json(PROP)).check_connection() == (True, None)
    assert _provider(_json({}, 404)).check_connection() == (True, "not_found")
    assert _provider(_json({}, 401)).check_connection() == (False, "auth")
    assert _provider(_json({}, 429)).check_connection() == (False, "rate_limited")


def test_oversized_body_is_unexpected_response():
    big = b"[" + b" " * (1024 * 1024 + 10) + b"]"
    with pytest.raises(ProviderError) as e:
        _provider(lambda req: httpx.Response(200, content=big)).property_facts(ADDR)
    assert e.value.code == "unexpected_response"
    with pytest.raises(ProviderError) as e:
        _provider(lambda req: httpx.Response(200, content=b"[]", headers={"content-length": "9999999"})).property_facts(ADDR)
    assert e.value.code == "unexpected_response"
