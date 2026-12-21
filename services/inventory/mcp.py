"""Model Context Protocol (MCP) JSON-RPC 2.0 endpoint exposing control-plane tools."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.inventory.schemas import McpRequest
from services.shared.auth import AuthenticatedPrincipal, require_scope
from services.shared.db import get_db
from services.shared.models import (
    CloudResource,
    ComplianceFinding,
    DriftCheckRecord,
    FocusCostRecord,
)

mcp_router = APIRouter(prefix="/mcp", tags=["mcp"])

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "query_inventory",
        "description": "Ask what runs where across AWS, Azure, and GCP with optional filters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cloud": {"type": "string", "enum": ["aws", "azure", "gcp"]},
                "owner": {"type": "string"},
                "env": {"type": "string"},
                "cost_center": {"type": "string"},
                "compliant": {"type": "boolean"},
            },
        },
    },
    {
        "name": "get_drift_status",
        "description": "Query latest Terraform configuration drift checks per cloud/env.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cloud": {"type": "string"},
                "env": {"type": "string"},
                "status": {"type": "string"},
            },
        },
    },
    {
        "name": "get_compliance_summary",
        "description": "Return compliance percentages and recorded policy findings.",
        "inputSchema": {"type": "object", "properties": {"cloud": {"type": "string"}}},
    },
    {
        "name": "get_non_compliant_resources",
        "description": "List non-compliant inventory resource IDs grouped by owner and cloud.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_cost_summary",
        "description": "Query normalized FOCUS monthly spend grouped by provider and owner.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "owner": {"type": "string"},
                "cloud": {"type": "string"},
                "env": {"type": "string"},
            },
        },
    },
]


def _handle_tool_call(db: Session, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "query_inventory":
        inv_stmt = select(CloudResource)
        for col_name in ("cloud", "owner", "env", "cost_center"):
            if val := args.get(col_name):
                inv_stmt = inv_stmt.where(getattr(CloudResource, col_name) == str(val))
        if "compliant" in args and args["compliant"] is not None:
            inv_stmt = inv_stmt.where(CloudResource.compliant.is_(bool(args["compliant"])))
        rows = db.scalars(inv_stmt.limit(100)).all()
        payload = [
            {
                "cloud": r.cloud,
                "resource_id": r.resource_id,
                "name": r.name,
                "type": r.resource_type,
                "region": r.region,
                "owner": r.owner,
                "cost_center": r.cost_center,
                "env": r.env,
                "compliant": r.compliant,
                "drift_status": r.drift_status,
            }
            for r in rows
        ]
        return {"count": len(payload), "resources": payload}

    if name == "get_drift_status":
        drift_stmt = select(DriftCheckRecord).order_by(DriftCheckRecord.id.desc())
        for col_name in ("cloud", "env", "status"):
            if val := args.get(col_name):
                drift_stmt = drift_stmt.where(getattr(DriftCheckRecord, col_name) == str(val))
        checks = db.scalars(drift_stmt.limit(50)).all()
        return {
            "checks": [
                {
                    "cloud": c.cloud,
                    "env": c.env,
                    "status": c.status,
                    "drifted_resources": c.drifted_resources_json,
                    "summary": c.summary,
                }
                for c in checks
            ]
        }

    if name == "get_compliance_summary":
        res_stmt = select(CloudResource)
        find_stmt = select(ComplianceFinding)
        if cloud := args.get("cloud"):
            res_stmt = res_stmt.where(CloudResource.cloud == str(cloud))
            find_stmt = find_stmt.where(ComplianceFinding.cloud == str(cloud))
        resources = db.scalars(res_stmt).all()
        findings = db.scalars(find_stmt).all()
        total = len(resources)
        compliant_count = sum(1 for r in resources if r.compliant)
        pct = round((compliant_count / total) * 100.0, 2) if total else 100.0
        return {
            "total_resources": total,
            "compliant_resources": compliant_count,
            "compliance_percent": pct,
            "open_findings": [
                {
                    "cloud": f.cloud,
                    "rule_id": f.rule_id,
                    "severity": f.severity,
                    "resource": f.resource_address,
                    "message": f.message,
                }
                for f in findings[:50]
            ],
        }

    if name == "get_non_compliant_resources":
        stmt = (
            select(CloudResource.owner, CloudResource.cloud, CloudResource.resource_id)
            .where(CloudResource.compliant.is_(False))
            .order_by(CloudResource.owner, CloudResource.cloud, CloudResource.resource_id)
        )
        by_owner_and_cloud: dict[str, dict[str, list[str]]] = {}
        for resource_owner, provider, resource_id in db.execute(stmt):
            clouds = by_owner_and_cloud.setdefault(resource_owner, {})
            clouds.setdefault(provider, []).append(resource_id)
        return {"by_owner": by_owner_and_cloud}

    if name == "get_cost_summary":
        cost_stmt = select(FocusCostRecord)
        if owner := args.get("owner"):
            cost_stmt = cost_stmt.where(FocusCostRecord.owner == str(owner))
        if cloud := args.get("cloud"):
            cost_stmt = cost_stmt.where(FocusCostRecord.provider_name == str(cloud).upper())
        if env := args.get("env"):
            cost_stmt = cost_stmt.where(FocusCostRecord.env == str(env))
        records = db.scalars(cost_stmt).all()
        total_billed = round(sum(r.billed_cost for r in records), 2)
        total_effective = round(sum(r.effective_cost for r in records), 2)
        by_owner: dict[str, float] = {}
        for r in records:
            by_owner[r.owner] = round(by_owner.get(r.owner, 0.0) + r.effective_cost, 2)
        return {
            "line_items": len(records),
            "total_billed_usd": total_billed,
            "total_effective_usd": total_effective,
            "by_owner": by_owner,
        }

    raise ValueError(f"Unknown MCP tool {name!r}")


@mcp_router.post("")
def mcp_dispatch(
    req: McpRequest,
    principal: AuthenticatedPrincipal = Depends(require_scope("agent:query")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Handle JSON-RPC 2.0 MCP initialize, tools/list, and tools/call methods."""
    if req.method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req.id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "cloud-control-plane-mcp", "version": "0.1.0"},
                "capabilities": {"tools": {}},
                "caller": principal.sub,
            },
        }

    if req.method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req.id,
            "result": {"tools": MCP_TOOLS},
        }

    if req.method == "tools/call":
        tool_name = str(req.params.get("name", ""))
        arguments = dict(req.params.get("arguments") or {})
        try:
            tool_result = _handle_tool_call(db, tool_name, arguments)
        except ValueError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req.id,
                "error": {"code": -32601, "message": str(exc)},
            }
        return {
            "jsonrpc": "2.0",
            "id": req.id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}],
                "isError": False,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req.id,
        "error": {"code": -32601, "message": f"Method {req.method!r} not found"},
    }
