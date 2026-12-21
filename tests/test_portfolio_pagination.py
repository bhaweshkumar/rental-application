import pytest

from rental_platform.services.api_client import AssessmentApiError


def _deal(index, *, deleted=False, archived=False, legacy_id=None):
    return {
        "id": f"backend-{index}", "deal_data": {"id": f"profile-{index}"},
        "status": "deleted" if deleted else "analysis",
        "deleted": deleted, "archived": archived,
        "source": ({"kind": "legacy_json", "legacy_id": legacy_id}
                   if legacy_id else {"kind": "backend"}),
    }


class PagedClient:
    def __init__(self, rows):
        self.rows = rows
        self.changed = False

    def list_deals_page(self, *, limit, offset, snapshot):
        items = self.rows[offset:offset + limit]
        end = offset + len(items)
        more = end < len(self.rows)
        return {
            "items": items, "total": len(self.rows), "offset": offset,
            "snapshot": "changed" if self.changed and offset else "stable",
            "has_more": more, "complete": not more,
            "next_offset": end if more else None,
        }


def test_complete_portfolio_reads_over_100_and_excludes_deleted_from_display(tmp_path):
    from rental_platform.services.portfolio_sources import load_portfolio

    rows = [_deal(i) for i in range(103)]
    rows[101] = _deal(101, deleted=True, legacy_id="imported-local")
    rows[102] = _deal(102, archived=True)
    client = PagedClient(rows)
    portfolio = load_portfolio(client, tmp_path / "deals.json")
    assert portfolio.backend_error is None and not portfolio.backend_partial
    assert len(portfolio.backend) == 102
    assert portfolio.mappings["imported-local"]["deleted"] is True
    assert any(deal["archived"] for deal in portfolio.backend)


def test_identity_check_rejects_deleted_or_archived_identity_on_later_page():
    from rental_platform.services.portfolio_sources import assert_local_save_safe

    rows = [_deal(i) for i in range(103)]
    rows[101] = _deal(101, deleted=True, legacy_id="old-legacy")
    rows[102] = _deal(102, archived=True)
    client = PagedClient(rows)
    for existing in ("backend-101", "profile-101", "old-legacy", "profile-102"):
        with pytest.raises(AssessmentApiError):
            assert_local_save_safe(client, existing)
    assert_local_save_safe(client, "new-local")


def test_changed_or_partial_deal_pages_fail_closed(tmp_path):
    from rental_platform.services.portfolio_sources import assert_local_save_safe, load_portfolio

    client = PagedClient([_deal(i) for i in range(101)])
    client.changed = True
    portfolio = load_portfolio(client, tmp_path / "deals.json")
    assert portfolio.backend_error and portfolio.mappings is None and portfolio.backend == []
    with pytest.raises(AssessmentApiError):
        assert_local_save_safe(client, "new-local")


@pytest.mark.parametrize("damage", ["duplicate", "missing_flag", "bad_source", "partial"])
def test_malformed_pagination_never_authorizes_identity_check(damage):
    from rental_platform.services.portfolio_sources import assert_local_save_safe

    client = PagedClient([_deal(0), _deal(1)])
    if damage == "duplicate":
        client.rows[1]["id"] = client.rows[0]["id"]
    elif damage == "missing_flag":
        del client.rows[0]["deleted"]
    elif damage == "bad_source":
        client.rows[0]["source"] = {"kind": "legacy_json"}
    else:
        client.list_deals_page = lambda **kwargs: {"items": [], "has_more": True}
    with pytest.raises(AssessmentApiError):
        assert_local_save_safe(client, "new-local")


def test_client_sends_pagination_and_snapshot():
    from rental_platform.services.api_client import AssessmentApiClient

    client = AssessmentApiClient(credential="test")
    client._request = lambda method, path: (method, path)
    assert client.list_deals_page(limit=10, offset=10, snapshot="a+b") == (
        "GET", "/deals/portfolio?limit=10&offset=10&snapshot=a%2Bb",
    )


def test_real_api_and_client_read_complete_portfolio(client, db, tmp_path, monkeypatch):
    """Exercise HTTP envelope parsing against an isolated in-memory backend."""
    from io import BytesIO
    from urllib.error import HTTPError
    from urllib.parse import urlsplit
    import uuid

    from app.auth.jwt import create_access_token
    from app.models.db import Deal, User
    from app.models.db.deal import DealStatus
    from app.models.db.legacy_import import LegacyDealImport
    from rental_platform.services.api_client import AssessmentApiClient
    from rental_platform.services.portfolio_sources import assert_local_save_safe, load_portfolio

    owner = User(email=f"{uuid.uuid4()}@example.com", display_name="Integration owner")
    db.add(owner)
    db.commit()
    rows = [Deal(id=f"{owner.id}-{i:03}", user_id=owner.id, deal_data={"id": f"profile-{i}"})
            for i in range(101)]
    rows[100].status = DealStatus.deleted
    db.add_all(rows)
    db.commit()
    db.add(LegacyDealImport(user_id=owner.id, deal_id=rows[100].id,
                            legacy_id="deleted-source", source_record={"id": "deleted-source"}))
    db.commit()
    token = create_access_token(user_id=owner.id)

    def local_open(request, *, timeout):
        target = urlsplit(request.full_url)
        path = target.path + (f"?{target.query}" if target.query else "")
        response = client.request(request.method, path, headers={"Authorization": f"Bearer {token}"})
        if response.status_code >= 400:
            raise HTTPError(request.full_url, response.status_code, "error", {}, BytesIO(response.content))
        return BytesIO(response.content)

    monkeypatch.setattr("rental_platform.services.api_client.urlopen", local_open)
    api = AssessmentApiClient(credential="test-local-credential")
    portfolio = load_portfolio(api, tmp_path / "deals.json")
    assert portfolio.backend_error is None and len(portfolio.backend) == 100
    assert portfolio.mappings["deleted-source"]["deleted"] is True
    with pytest.raises(AssessmentApiError):
        assert_local_save_safe(api, "profile-100")
