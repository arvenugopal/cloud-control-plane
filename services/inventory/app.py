"""FastAPI Inventory service with MCP endpoint, drift tracking, and Backstage entity sync."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any

from fastapi import Depends, FastAPI, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.inventory.drift_checker import record_drift_check
from services.inventory.mcp import mcp_router
from services.inventory.schemas import (
    ComplianceEvaluateRequest,
    DriftCheckOut,
    DriftEvaluateRequest,
    InventorySyncRequest,
    ResourceIn,
    ResourceOut,
)
from services.shared.auth import AuthenticatedPrincipal, OIDCVerifier, require_scope
from services.shared.compliance import build_compliance_summary, render_compliance_html
from services.shared.config import Settings, get_settings
from services.shared.db import create_db_engine, get_db, init_db
from services.shared.models import CloudResource, ComplianceFinding, DriftCheckRecord
from services.shared.telemetry import configure_telemetry


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct the Inventory FastAPI application."""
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
        title="Cloud Control Plane — Inventory & MCP API",
        version="0.1.0",
        lifespan=lifespan,
    )
    configure_telemetry(application, "ccp-inventory")
    application.include_router(mcp_router)

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "inventory"}

    @application.post("/api/v1/resources", response_model=ResourceOut, status_code=201)
    def upsert_resource(
        payload: ResourceIn,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:write")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> ResourceOut:
        row = db.scalar(
            select(CloudResource).where(CloudResource.resource_id == payload.resource_id)
        )
        if row is None:
            row = CloudResource(**payload.model_dump())
            db.add(row)
        else:
            for key, value in payload.model_dump().items():
                setattr(row, key, value)
        db.commit()
        db.refresh(row)
        return ResourceOut.model_validate(row, from_attributes=True)

    @application.post("/api/v1/resources/sync")
    def bulk_sync_resources(
        payload: InventorySyncRequest,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:write")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, int]:
        synced = 0
        for item in payload.resources:
            row = db.scalar(
                select(CloudResource).where(CloudResource.resource_id == item.resource_id)
            )
            if row is None:
                row = CloudResource(**item.model_dump())
                db.add(row)
            else:
                for key, value in item.model_dump().items():
                    setattr(row, key, value)
            synced += 1
        db.commit()
        return {"synced": synced}

    @application.get("/api/v1/resources", response_model=list[ResourceOut])
    def list_resources(
        cloud: str | None = None,
        owner: str | None = None,
        cost_center: str | None = None,
        env: str | None = None,
        compliant: bool | None = None,
        drift_status: str | None = None,
        limit: int | None = Query(
            default=None,
            ge=1,
            le=1000,
            description="Maximum resources to return (1–1000). Omit to return all matches.",
        ),
        offset: int = Query(
            default=0,
            ge=0,
            le=2**63 - 1,
            description="Number of matching resources to skip, in descending ID order.",
        ),
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> list[ResourceOut]:
        stmt = select(CloudResource)
        if cloud:
            stmt = stmt.where(CloudResource.cloud == cloud)
        if owner:
            stmt = stmt.where(CloudResource.owner == owner)
        if cost_center:
            stmt = stmt.where(CloudResource.cost_center == cost_center)
        if env:
            stmt = stmt.where(CloudResource.env == env)
        if compliant is not None:
            stmt = stmt.where(CloudResource.compliant.is_(compliant))
        if drift_status:
            stmt = stmt.where(CloudResource.drift_status == drift_status)
        rows = db.scalars(stmt.order_by(CloudResource.id.desc()).limit(limit).offset(offset)).all()
        return [ResourceOut.model_validate(r, from_attributes=True) for r in rows]

    @application.post("/api/v1/drift", response_model=DriftCheckOut, status_code=201)
    def evaluate_drift(
        payload: DriftEvaluateRequest,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:write")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> DriftCheckOut:
        record = record_drift_check(
            db,
            cloud=payload.cloud,
            env=payload.env,
            plan_exit_code=payload.plan_exit_code,
            plan_json=payload.plan_json,
        )
        return DriftCheckOut(
            id=record.id,
            cloud=record.cloud,
            env=record.env,
            status=record.status,
            plan_exit_code=record.plan_exit_code,
            drifted_resources=record.drifted_resources_json,
            summary=record.summary,
            checked_at=record.checked_at,
        )

    @application.get("/api/v1/drift", response_model=list[DriftCheckOut])
    def list_drift(
        cloud: str | None = None,
        status: str | None = None,
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> list[DriftCheckOut]:
        stmt = select(DriftCheckRecord)
        if cloud:
            stmt = stmt.where(DriftCheckRecord.cloud == cloud)
        if status:
            stmt = stmt.where(DriftCheckRecord.status == status)
        rows = db.scalars(stmt.order_by(DriftCheckRecord.id.desc())).all()
        return [
            DriftCheckOut(
                id=r.id,
                cloud=r.cloud,
                env=r.env,
                status=r.status,
                plan_exit_code=r.plan_exit_code,
                drifted_resources=r.drifted_resources_json,
                summary=r.summary,
                checked_at=r.checked_at,
            )
            for r in rows
        ]

    @application.post("/api/v1/compliance/report", response_model=None)
    def evaluate_compliance_report(
        payload: ComplianceEvaluateRequest,
        output_format: str = Query(default="json", pattern="^(json|html)$"),
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:write")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> Response | dict[str, Any]:
        summary = build_compliance_summary(payload.plans)
        for v in summary.violations:
            db.add(
                ComplianceFinding(
                    cloud=v["cloud"],
                    resource_address=v["resource_address"],
                    resource_type=v["resource_type"],
                    rule_id=v["rule_id"],
                    severity=v["severity"],
                    message=v["message"],
                    source="opa",
                )
            )
        db.commit()
        if output_format == "html":
            return Response(content=render_compliance_html(summary), media_type="text/html")
        return asdict(summary)

    @application.get("/api/v1/backstage/resources")
    def backstage_resource_entities(
        _principal: AuthenticatedPrincipal = Depends(require_scope("platform:read")),  # noqa: B008
        db: Session = Depends(get_db),  # noqa: B008
    ) -> dict[str, Any]:
        rows = db.scalars(select(CloudResource)).all()
        entities = [
            {
                "apiVersion": "backstage.io/v1alpha1",
                "kind": "Resource",
                "metadata": {
                    "name": f"{r.cloud}-{r.env}-{r.name}".lower()[:60],
                    "annotations": {
                        "cloud-control-plane.io/cloud": r.cloud,
                        "cloud-control-plane.io/cost-center": r.cost_center,
                        "cloud-control-plane.io/compliant": str(r.compliant).lower(),
                        "cloud-control-plane.io/drift-status": r.drift_status,
                    },
                },
                "spec": {
                    "type": r.resource_type,
                    "owner": f"group:default/{r.owner}",
                    "system": "cloud-control-plane",
                },
            }
            for r in rows
        ]
        return {"items": entities}

    return application


app = create_app()
