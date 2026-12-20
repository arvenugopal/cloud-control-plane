"""Pydantic schemas for the FinOps FOCUS API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class FinopsIngestRequest(BaseModel):
    """Multi-cloud billing ingest batch (JSON records or CSV payload)."""

    source: Literal["aws_cur", "azure_export", "gcp_bigquery"]
    records: list[dict[str, Any]] = Field(default_factory=list)
    csv_content: str | None = None


class FinopsIngestResponse(BaseModel):
    """Count of normalized FOCUS line items inserted."""

    source: str
    ingested_count: int
    total_effective_usd: float


class BudgetAlertRequest(BaseModel):
    """Budget evaluation request across cost centers."""

    budgets_by_cost_center: dict[str, float]
    elapsed_days: int = Field(default=15, ge=1, le=31)
    total_days_in_month: int = Field(default=30, ge=28, le=31)
