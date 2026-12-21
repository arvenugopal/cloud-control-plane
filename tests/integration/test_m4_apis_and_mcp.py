"""End-to-end integration tests for Inventory, FinOps, OIDC auth, Drift, and MCP APIs."""

from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient


def test_oidc_rejects_missing_expired_and_insufficient_scope_tokens(
    inventory_client: TestClient,
    token_factory: Any,
) -> None:
    assert inventory_client.get("/healthz").status_code == 200
    assert inventory_client.get("/api/v1/resources").status_code == 401

    expired_token = token_factory(expires_in_seconds=-60)
    assert (
        inventory_client.get(
            "/api/v1/resources",
            headers={"Authorization": f"Bearer {expired_token}"},
        ).status_code
        == 401
    )

    read_only_token = token_factory(scope="platform:read")
    resp = inventory_client.post(
        "/api/v1/resources",
        headers={"Authorization": f"Bearer {read_only_token}"},
        json={
            "cloud": "aws",
            "account_id": "123456789012",
            "region": "ap-southeast-1",
            "resource_type": "aws_eks_cluster",
            "resource_id": "arn:aws:eks:ap-southeast-1:123456789012:cluster/ccp-dev",
            "name": "ccp-dev",
        },
    )
    assert resp.status_code == 403


def test_inventory_drift_compliance_and_backstage_sync_flow(
    inventory_client: TestClient,
    token_factory: Any,
) -> None:
    headers = {"Authorization": f"Bearer {token_factory()}"}

    sync_resp = inventory_client.post(
        "/api/v1/resources/sync",
        headers=headers,
        json={
            "resources": [
                {
                    "cloud": "aws",
                    "account_id": "123456789012",
                    "region": "ap-southeast-1",
                    "resource_type": "aws_db_instance",
                    "resource_id": "module.aws.aws_db_instance.platform",
                    "name": "platform",
                    "owner": "payments-core",
                    "cost_center": "cc-4210",
                    "env": "prod",
                    "app": "ledger",
                    "compliant": True,
                },
                {
                    "cloud": "gcp",
                    "account_id": "ccp-prod",
                    "region": "asia-southeast1",
                    "resource_type": "google_storage_bucket",
                    "resource_id": "gs://ccp-prod-archive",
                    "name": "archive",
                    "owner": "platform-core",
                    "cost_center": "cc-1001",
                    "env": "prod",
                    "app": "archive",
                    "compliant": False,
                },
            ]
        },
    )
    assert sync_resp.status_code == 200
    assert sync_resp.json()["synced"] == 2

    drift_resp = inventory_client.post(
        "/api/v1/drift",
        headers=headers,
        json={
            "cloud": "aws",
            "env": "prod",
            "plan_exit_code": 2,
            "plan_json": {
                "resource_changes": [
                    {
                        "address": "module.aws.aws_db_instance.platform",
                        "type": "aws_db_instance",
                        "change": {"actions": ["update"]},
                    }
                ]
            },
        },
    )
    assert drift_resp.status_code == 201
    assert drift_resp.json()["status"] == "drifted"

    filtered = inventory_client.get(
        "/api/v1/resources?cloud=aws&drift_status=drifted", headers=headers
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    comp_html = inventory_client.post(
        "/api/v1/compliance/report?output_format=html",
        headers=headers,
        json={
            "plans": [
                {
                    "resource_changes": [
                        {
                            "address": "aws_db_instance.bad",
                            "type": "aws_db_instance",
                            "change": {
                                "actions": ["create"],
                                "after": {"storage_encrypted": False, "tags": {"owner": "x"}},
                            },
                        }
                    ]
                }
            ]
        },
    )
    assert comp_html.status_code == 200
    assert "text/html" in comp_html.headers["content-type"]
    assert "CCP-ENC-001" in comp_html.text

    backstage = inventory_client.get("/api/v1/backstage/resources", headers=headers)
    assert backstage.status_code == 200
    assert len(backstage.json()["items"]) == 2


def test_finops_ingest_forecast_alerts_and_mcp_cross_query(
    inventory_client: TestClient,
    finops_client: TestClient,
    token_factory: Any,
) -> None:
    headers = {"Authorization": f"Bearer {token_factory()}"}

    ingest_resp = finops_client.post(
        "/api/v1/finops/ingest",
        headers=headers,
        json={
            "source": "aws_cur",
            "records": [
                {
                    "bill/PayerAccountId": "111",
                    "lineItem/UsageAccountId": "222",
                    "product/regionCode": "ap-southeast-1",
                    "product/ProductName": "Amazon EKS",
                    "lineItem/ResourceId": "eks-core-01",
                    "lineItem/UnblendedCost": "600.0",
                    "lineItem/NetUnblendedCost": "500.0",
                    "lineItem/UsageAmount": "360",
                    "lineItem/UsageStartDate": "2026-12-01T00:00:00Z",
                    "lineItem/UsageEndDate": "2026-12-15T00:00:00Z",
                    "resourceTags/user:owner": "payments-core",
                    "resourceTags/user:cost_center": "cc-4210",
                    "resourceTags/user:env": "prod",
                    "resourceTags/user:app": "checkout",
                }
            ],
        },
    )
    assert ingest_resp.status_code == 201
    assert ingest_resp.json()["total_effective_usd"] == 500.0

    card = finops_client.get("/api/v1/finops/backstage-card?owner=payments-core", headers=headers)
    assert card.status_code == 200
    assert card.json()["mtd_effective_usd"] == 500.0

    alerts = finops_client.post(
        "/api/v1/finops/alerts",
        headers=headers,
        json={
            "budgets_by_cost_center": {"cc-4210": 900.0},
            "elapsed_days": 15,
            "total_days_in_month": 30,
        },
    )
    assert alerts.status_code == 200
    assert alerts.json()["alert_count"] == 1
    assert alerts.json()["alerts"][0]["severity"] == "CRITICAL"

    mcp_list = inventory_client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert mcp_list.status_code == 200
    tool_names = {t["name"] for t in mcp_list.json()["result"]["tools"]}
    assert tool_names == {
        "query_inventory",
        "get_drift_status",
        "get_compliance_summary",
        "get_non_compliant_resources",
        "get_cost_summary",
    }

    mcp_cost = inventory_client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "get_cost_summary", "arguments": {"owner": "payments-core"}},
        },
    )
    assert mcp_cost.status_code == 200
    parsed = json.loads(mcp_cost.json()["result"]["content"][0]["text"])
    assert parsed["total_effective_usd"] == 500.0
    assert parsed["by_owner"]["payments-core"] == 500.0


def _non_compliant_resources(client: TestClient, token: str) -> dict[str, Any]:
    response = client.post(
        "/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_non_compliant_resources", "arguments": {}},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "error" not in body
    return json.loads(body["result"]["content"][0]["text"])


def test_mcp_non_compliant_resources_empty(
    inventory_client: TestClient, token_factory: Any
) -> None:
    result = _non_compliant_resources(inventory_client, token_factory(scope="agent:query"))
    assert result == {"by_owner": {}}


def test_mcp_non_compliant_resources_by_owner_and_cloud(
    inventory_client: TestClient, token_factory: Any
) -> None:
    resources = [
        {
            "resource_id": resource_id,
            "name": resource_id,
            "cloud": cloud,
            "owner": owner,
            "compliant": compliant,
            "account_id": "sample",
            "region": "test-region",
            "resource_type": "bucket",
        }
        for resource_id, cloud, owner, compliant in [
            ("bucket-z", "aws", "payments", False),
            ("bucket-b", "gcp", "payments", False),
            ("bucket-c", "aws", "search", False),
            ("bucket-d", "aws", "payments", True),
            ("bucket-a", "aws", "payments", False),
        ]
    ]
    sync = inventory_client.post(
        "/api/v1/resources/sync",
        headers={"Authorization": f"Bearer {token_factory(scope='platform:write')}"},
        json={"resources": resources},
    )
    assert sync.status_code == 200
    result = _non_compliant_resources(inventory_client, token_factory(scope="agent:query"))
    assert result == {
        "by_owner": {
            "payments": {"aws": ["bucket-a", "bucket-z"], "gcp": ["bucket-b"]},
            "search": {"aws": ["bucket-c"]},
        }
    }
