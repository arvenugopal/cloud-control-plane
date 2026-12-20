"""SQLAlchemy 2.0 ORM models for Inventory, Drift, FOCUS Cost, and Compliance."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all control-plane database tables."""


class CloudResource(Base):
    """Canonical multi-cloud inventory item synced nightly or from Crossplane."""

    __tablename__ = "cloud_resources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cloud: Mapped[str] = mapped_column(String(16), index=True)
    account_id: Mapped[str] = mapped_column(String(128), index=True)
    region: Mapped[str] = mapped_column(String(64), index=True)
    resource_type: Mapped[str] = mapped_column(String(128), index=True)
    resource_id: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    owner: Mapped[str] = mapped_column(String(64), index=True)
    cost_center: Mapped[str] = mapped_column(String(32), index=True)
    env: Mapped[str] = mapped_column(String(16), index=True)
    app: Mapped[str] = mapped_column(String(64), index=True)
    compliant: Mapped[bool] = mapped_column(Boolean, default=True)
    drift_status: Mapped[str] = mapped_column(String(32), default="in_sync")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class DriftCheckRecord(Base):
    """Recorded execution of a terraform plan drift check per cloud and env."""

    __tablename__ = "drift_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cloud: Mapped[str] = mapped_column(String(16), index=True)
    env: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    plan_exit_code: Mapped[int] = mapped_column(Integer)
    drifted_resources_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class FocusCostRecord(Base):
    """FOCUS 1.0 canonical multi-cloud billing line item."""

    __tablename__ = "focus_cost_line_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_name: Mapped[str] = mapped_column(String(32), index=True)
    billing_account_id: Mapped[str] = mapped_column(String(128), index=True)
    sub_account_id: Mapped[str] = mapped_column(String(128), index=True)
    region_id: Mapped[str] = mapped_column(String(64), index=True)
    service_name: Mapped[str] = mapped_column(String(128), index=True)
    service_category: Mapped[str] = mapped_column(String(64), default="Compute")
    resource_id: Mapped[str] = mapped_column(String(256), index=True)
    resource_name: Mapped[str] = mapped_column(String(256), default="")
    charge_category: Mapped[str] = mapped_column(String(32), default="Usage")
    pricing_category: Mapped[str] = mapped_column(String(32), default="Standard")
    billed_cost: Mapped[float] = mapped_column(Float, default=0.0)
    effective_cost: Mapped[float] = mapped_column(Float, default=0.0)
    list_cost: Mapped[float] = mapped_column(Float, default=0.0)
    consumed_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    consumed_unit: Mapped[str] = mapped_column(String(32), default="Hours")
    billing_currency: Mapped[str] = mapped_column(String(8), default="USD")
    charge_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    charge_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    owner: Mapped[str] = mapped_column(String(64), default="unallocated", index=True)
    cost_center: Mapped[str] = mapped_column(String(32), default="unallocated", index=True)
    env: Mapped[str] = mapped_column(String(16), default="unknown", index=True)
    app: Mapped[str] = mapped_column(String(64), default="unknown", index=True)
    tags_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ComplianceFinding(Base):
    """OPA/Conftest or Kyverno policy evaluation finding."""

    __tablename__ = "compliance_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cloud: Mapped[str] = mapped_column(String(16), index=True)
    resource_address: Mapped[str] = mapped_column(String(256))
    resource_type: Mapped[str] = mapped_column(String(128))
    rule_id: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
