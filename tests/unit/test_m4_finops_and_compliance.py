"""Unit tests for Milestone 4 FOCUS normalizers, analytics, and compliance reporting."""

from __future__ import annotations

import json
from pathlib import Path

from services.finops.analytics import (
    detect_idle_waste,
    evaluate_budget_alerts,
    forecast_month_end,
    summarize_costs,
)
from services.finops.ingesters import (
    ingest_from_source,
    parse_aws_cur_row,
    parse_azure_cost_row,
    parse_gcp_billing_row,
)
from services.shared.compliance import build_compliance_summary, render_compliance_html
from services.shared.models import CloudResource

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_focus_normalization_across_aws_azure_gcp() -> None:
    aws_row = parse_aws_cur_row(
        {
            "bill/PayerAccountId": "111111111111",
            "lineItem/UsageAccountId": "222222222222",
            "product/regionCode": "ap-southeast-1",
            "product/ProductName": "Amazon RDS Service",
            "lineItem/ResourceId": "arn:aws:rds:ap-southeast-1:222222222222:db:ledger",
            "lineItem/UnblendedCost": "120.50",
            "lineItem/NetUnblendedCost": "100.00",
            "lineItem/UsageAmount": "720",
            "lineItem/UsageStartDate": "2026-12-01T00:00:00Z",
            "lineItem/UsageEndDate": "2026-12-15T00:00:00Z",
            "resourceTags/user:owner": "payments-core",
            "resourceTags/user:cost_center": "cc-4210",
            "resourceTags/user:env": "prod",
            "resourceTags/user:app": "ledger",
        }
    )
    assert aws_row.provider_name == "AWS"
    assert aws_row.service_category == "Databases"
    assert aws_row.billed_cost == 120.5
    assert aws_row.effective_cost == 100.0
    assert aws_row.owner == "payments-core"
    assert aws_row.cost_center == "cc-4210"

    azure_row = parse_azure_cost_row(
        {
            "SubscriptionId": "sub-123",
            "ResourceLocation": "southeastasia",
            "MeterCategory": "Storage",
            "ResourceId": "/subscriptions/sub-123/rg/sa/stledger",
            "CostInBillingCurrency": "60.0",
            "AmortizedCost": "54.0",
            "Quantity": "1000",
            "Date": "2026-12-10",
            "Tags": (
                '{"owner": "payments-core", "cost_center": "cc-4210", '
                '"env": "prod", "app": "archive"}'
            ),
        }
    )
    assert azure_row.provider_name == "AZURE"
    assert azure_row.service_category == "Storage"
    assert azure_row.effective_cost == 54.0
    assert azure_row.owner == "payments-core"

    gcp_row = parse_gcp_billing_row(
        {
            "billing_account_id": "010101-AAAAAA-BBBBBB",
            "project": {"id": "ccp-platform-prod"},
            "service": {"description": "Kubernetes Engine"},
            "location": {"region": "asia-southeast1"},
            "resource": {"global_name": "//container.googleapis.com/projects/ccp/clusters/main"},
            "cost": 250.0,
            "credits": [{"name": "Sustained Use", "amount": -50.0}],
            "usage": {"amount": 36000, "unit": "seconds"},
            "usage_start_time": "2026-12-01T00:00:00Z",
            "usage_end_time": "2026-12-15T00:00:00Z",
            "labels": [
                {"key": "owner", "value": "platform-core"},
                {"key": "cost_center", "value": "cc-1001"},
                {"key": "env", "value": "prod"},
                {"key": "app", "value": "checkout"},
            ],
        }
    )
    assert gcp_row.provider_name == "GCP"
    assert gcp_row.service_category == "Containers"
    assert gcp_row.billed_cost == 250.0
    assert gcp_row.effective_cost == 200.0
    assert gcp_row.cost_center == "cc-1001"


def test_finops_csv_ingest_waste_forecast_and_alerts() -> None:
    csv_text = (
        "lineItem/UsageAccountId,product/ProductName,product/regionCode,"
        "lineItem/ResourceId,lineItem/UnblendedCost,lineItem/NetUnblendedCost,"
        "lineItem/UsageAmount,resourceTags/user:owner,resourceTags/user:cost_center\n"
        "123,Amazon EC2,ap-southeast-1,i-idle-01,85.0,85.0,0,\n"
    )
    rows = ingest_from_source("aws_cur", [], csv_content=csv_text)
    assert len(rows) == 1
    assert rows[0].owner == "unallocated"

    inv = [
        CloudResource(
            cloud="azure",
            account_id="sub-1",
            region="southeastasia",
            resource_type="Microsoft.Compute/disks",
            resource_id="disk-orphan-1",
            name="orphan-disk",
            owner="payments-core",
            cost_center="cc-4210",
            env="dev",
            app="api",
            metadata_json={"unattached": True, "monthly_cost_usd": 32.5},
        )
    ]
    waste = detect_idle_waste(rows, inv)
    assert waste["waste_count"] == 2
    assert waste["potential_monthly_savings_usd"] == 117.5

    cost_sum = summarize_costs(rows, group_by="provider_name")
    assert cost_sum["total_effective_usd"] == 85.0

    forecast = forecast_month_end(
        rows, elapsed_days=15, total_days_in_month=30, monthly_budget_usd=100.0
    )
    assert forecast["forecast_month_end_usd"] == 170.0
    assert forecast["projected_variance_usd"] == 70.0

    alerts = evaluate_budget_alerts(
        rows,
        budgets_by_cost_center={"unallocated": 150.0},
        elapsed_days=15,
        total_days_in_month=30,
    )
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "CRITICAL"


def test_compliance_summary_and_xss_safe_html_report() -> None:
    compliant_plan = json.loads(
        (REPO_ROOT / "policy/opa/fixtures/compliant_plan.json").read_text(encoding="utf-8")
    )
    non_compliant_plan = json.loads(
        (REPO_ROOT / "policy/opa/fixtures/non_compliant_plan.json").read_text(encoding="utf-8")
    )
    # Inject a potentially malicious resource address to confirm HTML autoescaping
    non_compliant_plan["resource_changes"][1]["address"] = "<script>alert(1)</script>"

    summary = build_compliance_summary([compliant_plan, non_compliant_plan])
    assert summary.total_checked == 6
    assert summary.passed == 3
    assert summary.failed == 3
    assert summary.compliance_percent == 50.0
    assert summary.by_cloud["aws"]["checked"] == 5

    html = render_compliance_html(summary)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
