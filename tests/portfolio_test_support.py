"""Paginated backend contract for pre-existing page test doubles."""
import os
from pathlib import Path


class PaginatedPortfolioClient:
    def local_source(self):
        return {"path": str(Path(os.environ.get("LOCAL_DEALS_PATH", "deals.json")).resolve())}

    def list_deals_page(self, *, limit=100, offset=0, snapshot=None):
        mapping_page = self.list_legacy_mappings(limit=100, offset=0, snapshot=None)
        if mapping_page.get("complete") is not True:
            return {"items": [], "has_more": True}
        mappings = {item["deal_id"]: item for item in mapping_page["items"]}
        deals = []
        seen = set()
        for deal in self.list():
            mapping = mappings.get(deal["id"])
            status = deal.get("status", "analysis")
            deleted = mapping["deleted"] if mapping else status == "deleted"
            source = ({"kind": "legacy_json", "legacy_id": mapping["legacy_id"]}
                      if mapping else {"kind": "backend"})
            deals.append({**deal, "status": status, "deleted": deleted,
                          "archived": mapping["archived"] if mapping else False,
                          "source": source})
            seen.add(deal["id"])
        for deal_id, mapping in mappings.items():
            if deal_id not in seen:
                deals.append({
                    "id": deal_id, "status": "deleted" if mapping["deleted"] else "analysis",
                    "deleted": mapping["deleted"], "archived": mapping["archived"],
                    "deal_data": {"id": mapping["legacy_id"]},
                    "source": {"kind": "legacy_json", "legacy_id": mapping["legacy_id"]},
                })
        end = min(offset + limit, len(deals))
        more = end < len(deals)
        return {"items": deals[offset:end], "total": len(deals), "offset": offset,
                "snapshot": "stable", "has_more": more, "complete": not more,
                "next_offset": end if more else None}
