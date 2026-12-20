"""Pydantic request and response schemas for the Inventory service."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ResourceIn(BaseModel):
    """Cloud resource inventory record synced from AWS, Azure, or GCP."""

    cloud: Literal["aws", "azure", "gcp"]
    account_id: str = Field(min_length=1, max_length=128)
    region: str = Field(min_length=2, max_length=64)
    resource_type: str = Field(min_length=2, max_length=128)
    resource_id: str = Field(min_length=2, max_length=256)
    name: str = Field(min_length=1, max_length=256)
    owner: str = Field(default="unallocated", max_length=64)
    cost_center: str = Field(default="unallocated", max_length=32)
    env: str = Field(default="dev", max_length=16)
    app: str = Field(default="unknown", max_length=64)
    compliant: bool = True
    drift_status: Literal["in_sync", "drifted", "error"] = "in_sync"
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class ResourceOut(ResourceIn):
    """Serialized cloud resource inventory record."""

    id: int
    discovered_at: datetime


class InventorySyncRequest(BaseModel):
    """Bulk discovery payload from scheduled multi-cloud readers."""

    resources: list[ResourceIn]


class DriftEvaluateRequest(BaseModel):
    """Submitted Terraform plan-json result from scheduled drift checker."""

    cloud: Literal["aws", "azure", "gcp"]
    env: Literal["dev", "stage", "prod"]
    plan_exit_code: int = Field(ge=0, le=2)
    plan_json: dict[str, Any] = Field(default_factory=dict)


class DriftCheckOut(BaseModel):
    """Recorded drift check result."""

    id: int
    cloud: str
    env: str
    status: str
    plan_exit_code: int
    drifted_resources: list[str]
    summary: str
    checked_at: datetime


class ComplianceEvaluateRequest(BaseModel):
    """Plans payload to evaluate against platform guardrails."""

    plans: list[dict[str, Any]]


class McpRequest(BaseModel):
    """JSON-RPC 2.0 request envelope for MCP endpoint."""

    jsonrpc: str = "2.0"
    id: str | int | None = None
    method: str
    params: dict[str, Any] = Field(default_factory=dict)
