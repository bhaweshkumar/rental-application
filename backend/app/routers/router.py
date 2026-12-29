"""Assembles all v1 sub-routers into the top-level api_v1_router.

Phase 1 exports only the /health sub-router. Auth, deals, calculations, and
reports routers will be added in Phases 2 and 3.
"""
from fastapi import APIRouter

from app.auth.router import router as auth_router
from app.routers.v1.attachments import router as attachments_router
from app.routers.v1.deals import activity_router, router as deals_router
from app.routers.v1.deal_settings import router as deal_settings_router
from app.routers.v1.evaluations import router as evaluations_router
from app.routers.v1.actuals import router as actuals_router
from app.routers.v1.imports import router as imports_router
from app.routers.v1.market import router as market_router
from app.routers.v1.providers import router as providers_router
from app.routers.v1.tasks import router as tasks_router
from app.routers.v1.scenarios import router as scenarios_router
from app.routers.v1.properties import router as properties_router
from app.routers.v1.leases import router as leases_router
from app.routers.v1.webhooks import router as webhooks_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(deals_router)
api_v1_router.include_router(activity_router)
api_v1_router.include_router(deal_settings_router)
api_v1_router.include_router(attachments_router)
api_v1_router.include_router(evaluations_router)
api_v1_router.include_router(actuals_router)
api_v1_router.include_router(scenarios_router)
api_v1_router.include_router(properties_router)
api_v1_router.include_router(leases_router)
api_v1_router.include_router(imports_router)
api_v1_router.include_router(providers_router)
api_v1_router.include_router(tasks_router)
api_v1_router.include_router(market_router)
api_v1_router.include_router(webhooks_router)

# Phase 3 will add: from app.routers.v1.deals import deals_router, etc.
