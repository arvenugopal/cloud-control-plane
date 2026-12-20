"""FastAPI FinOps service providing FOCUS cost ingestion, forecasts, waste, and alerts."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.finops.analytics import (
    detect_idle_waste,
    evaluate_budget_alerts,
    forecast_month_end,
    summarize_costs,
)
from services.finops.ingesters import ingest_from_source
from services.finops.schemas import (
    BudgetAlertRequest,
    FinopsIngestRequest,
    FinopsIngestResponse,
)
from services.shared.auth import AuthenticatedPrincipal, OIDCVerifier, require_scope
from services.shared.config import Settings, get_settings
from services.shared.db import create_db_engine, get_db, init_db
from services.shared.models import CloudResource, FocusCostRecord
from services.shared.telemetry import configure_telemetry


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct the FinOps FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(cfg.database_url)
        application.state.settings = cfg
        application.state.oidc_verifier = OIDCVerifier(cfg)
        application.state.engine = engine
        application.state.session_factory = init_db(engine)
        yield
        engine.dispose()

    application = FastAPI(
        title="Cloud Control Plane — FinOps FOCUS API",
        version="0.1.0",
        lifespan=lifespan,
    )
    configure_telemetry(application, "ccp-finops")

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "finops"}

    @application.post("/api/v1/finops/ingest", response_model=FinopsIngestResponse, status_code=201)
    def ingest_costs(
        payload: FinopsIngestRequest,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:write")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> FinopsIngestResponse:
        rows = ingest_from_source(payload.source, payload.records, payload.csv_content)
        db.add_all(rows)
        db.commit()
        total_eff = round(sum(r.effective_cost for r in rows), 2)
        return FinopsIngestResponse(
            source=payload.source,
            ingested_count=len(rows),
            total_effective_usd=total_eff,
        )

    @application.get("/api/v1/finops/costs")
    def get_costs(
        group_by: str = Query(
            default="owner",
            pattern="^(owner|cost_center|service_name|provider_name|env|app)$",
        ),
        cloud: str | None = None,
        env: str | None = None,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        stmt = select(FocusCostRecord)
        if cloud:
            stmt = stmt.where(FocusCostRecord.provider_name == cloud.upper())
        if env:
            stmt = stmt.where(FocusCostRecord.env == env)
        records = list(db.scalars(stmt).all())
        return summarize_costs(records, group_by=group_by)

    @application.get("/api/v1/finops/waste")
    def get_waste(
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        cost_records = list(db.scalars(select(FocusCostRecord)).all())
        inventory = list(db.scalars(select(CloudResource)).all())
        return detect_idle_waste(cost_records, inventory)

    @application.get("/api/v1/finops/forecast")
    def get_forecast(
        elapsed_days: int = Query(default=15, ge=1, le=31),
        total_days_in_month: int = Query(default=30, ge=28, le=31),
        monthly_budget_usd: float | None = Query(default=None, gt=0),
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        records = list(db.scalars(select(FocusCostRecord)).all())
        budget = monthly_budget_usd or cfg.default_monthly_budget_usd
        return forecast_month_end(
            records,
            elapsed_days=elapsed_days,
            total_days_in_month=total_days_in_month,
            monthly_budget_usd=budget,
        )

    @application.post("/api/v1/finops/alerts")
    def check_alerts(
        payload: BudgetAlertRequest,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        records = list(db.scalars(select(FocusCostRecord)).all())
        alerts = evaluate_budget_alerts(
            records,
            budgets_by_cost_center=payload.budgets_by_cost_center,
            elapsed_days=payload.elapsed_days,
            total_days_in_month=payload.total_days_in_month,
        )
        return {"alert_count": len(alerts), "alerts": alerts}

    @application.get("/api/v1/finops/backstage-card")
    def backstage_cost_card(
        owner: str | None = None,
        cost_center: str | None = None,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        stmt = select(FocusCostRecord)
        if owner:
            stmt = stmt.where(FocusCostRecord.owner == owner)
        if cost_center:
            stmt = stmt.where(FocusCostRecord.cost_center == cost_center)
        records = list(db.scalars(stmt).all())
        by_cloud = summarize_costs(records, group_by="provider_name")
        forecast = forecast_month_end(records, monthly_budget_usd=cfg.default_monthly_budget_usd)
        return {
            "owner": owner or "all",
            "cost_center": cost_center or "all",
            "mtd_effective_usd": by_cloud["total_effective_usd"],
            "forecast_month_end_usd": forecast["forecast_month_end_usd"],
            "by_cloud": by_cloud["breakdown"],
        }

    return application


app = create_app()
