"""Version 1 REST API router aggregation."""

from fastapi import APIRouter

from backend.app.api.v1 import (
    analysis,
    auth,
    contracts,
    dashboard,
    graph,
    journeys,
    projects,
    reports,
    repositories,
    simulations,
    symbols,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_v1_router.include_router(projects.router, prefix="/projects", tags=["Projects"])
api_v1_router.include_router(repositories.router, prefix="/repositories", tags=["Repositories"])
api_v1_router.include_router(symbols.router, prefix="/symbols", tags=["Code Explorer"])
api_v1_router.include_router(graph.router, prefix="/graph", tags=["Architecture Graph"])
api_v1_router.include_router(journeys.router, prefix="/journeys", tags=["ImpactTwin Journeys"])
api_v1_router.include_router(analysis.router, prefix="/analysis", tags=["Change Impact Analysis"])
api_v1_router.include_router(contracts.router, prefix="/contracts", tags=["API Contract Testing"])
api_v1_router.include_router(simulations.router, prefix="/simulations", tags=["Failure Simulator"])
api_v1_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
api_v1_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
