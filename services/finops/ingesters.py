"""Cloud billing normalizers mapping AWS CUR 2.0, Azure Cost Export, and GCP BigQuery to FOCUS."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any

from services.shared.models import FocusCostRecord

_SERVICE_CATEGORY_HINTS = {
    "ec2": "Compute",
    "compute": "Compute",
    "virtual machines": "Compute",
    "kubernetes": "Containers",
    "eks": "Containers",
    "aks": "Containers",
    "gke": "Containers",
    "rds": "Databases",
    "sql": "Databases",
    "postgres": "Databases",
    "s3": "Storage",
    "storage": "Storage",
    "blob": "Storage",
    "vpc": "Networking",
    "nat": "Networking",
    "kms": "Security",
    "key vault": "Security",
}


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value or "").strip()
    if not text:
        return datetime.now(UTC)
    text = text.replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _infer_category(service_name: str) -> str:
    lower = service_name.lower()
    for needle, cat in _SERVICE_CATEGORY_HINTS.items():
        if needle in lower:
            return cat
    return "Other"


def _extract_governance_dims(tags: dict[str, Any]) -> tuple[str, str, str, str]:
    normalized = {str(k).lower(): str(v).strip() for k, v in tags.items() if v is not None}
    owner = normalized.get("owner") or "unallocated"
    cost_center = normalized.get("cost_center") or "unallocated"
    env = normalized.get("env") or "unknown"
    app = normalized.get("app") or "unknown"
    return owner, cost_center, env, app


def parse_aws_cur_row(row: dict[str, Any]) -> FocusCostRecord:
    """Normalize one AWS CUR 2.0 row (CSV dot/slash keys or nested tags) into FOCUS 1.0."""
    tags: dict[str, Any] = {}
    if isinstance(row.get("resource_tags"), dict):
        tags.update(row["resource_tags"])
    for key, val in row.items():
        if key.startswith("resourceTags/user:") and val:
            tags[key.split("resourceTags/user:", 1)[1]] = val
        elif key.startswith("resource_tags_user_") and val:
            tags[key.split("resource_tags_user_", 1)[1]] = val

    owner, cost_center, env, app = _extract_governance_dims(tags)
    service_name = str(
        row.get("product/ProductName")
        or row.get("lineItem/ProductCode")
        or row.get("product_code")
        or "AWS"
    )
    billed = float(row.get("lineItem/UnblendedCost") or row.get("unblended_cost") or 0.0)
    effective = float(
        row.get("lineItem/NetUnblendedCost")
        or row.get("net_unblended_cost")
        or row.get("EffectiveCost")
        or billed
    )
    list_cost = float(row.get("pricing/publicOnDemandCost") or billed)

    return FocusCostRecord(
        provider_name="AWS",
        billing_account_id=str(
            row.get("bill/PayerAccountId") or row.get("payer_account_id") or "000000000000"
        ),
        sub_account_id=str(
            row.get("lineItem/UsageAccountId") or row.get("usage_account_id") or "000000000000"
        ),
        region_id=str(row.get("product/regionCode") or row.get("region") or "ap-southeast-1"),
        service_name=service_name,
        service_category=_infer_category(service_name),
        resource_id=str(row.get("lineItem/ResourceId") or row.get("resource_id") or "unknown"),
        resource_name=str(
            row.get("resource_name") or row.get("lineItem/ResourceId") or "unknown"
        ).split("/")[-1],
        charge_category=str(row.get("lineItem/LineItemType") or "Usage"),
        pricing_category=str(row.get("pricing/term") or "OnDemand"),
        billed_cost=round(billed, 6),
        effective_cost=round(effective, 6),
        list_cost=round(list_cost, 6),
        consumed_quantity=float(row.get("lineItem/UsageAmount") or row.get("usage_amount") or 0.0),
        consumed_unit=str(row.get("pricing/unit") or "Hours"),
        billing_currency=str(row.get("lineItem/CurrencyCode") or "USD"),
        charge_period_start=_parse_dt(
            row.get("lineItem/UsageStartDate") or row.get("usage_start")
        ),
        charge_period_end=_parse_dt(row.get("lineItem/UsageEndDate") or row.get("usage_end")),
        owner=owner,
        cost_center=cost_center,
        env=env,
        app=app,
        tags_json=tags,
    )


def parse_azure_cost_row(row: dict[str, Any]) -> FocusCostRecord:
    """Normalize one Azure Cost Management Export row into FOCUS 1.0."""
    raw_tags = row.get("Tags") or row.get("tags") or {}
    if isinstance(raw_tags, str):
        tags: dict[str, Any] = json.loads(raw_tags) if raw_tags.strip() else {}
    elif isinstance(raw_tags, dict):
        tags = dict(raw_tags)
    else:
        tags = {}

    owner, cost_center, env, app = _extract_governance_dims(tags)
    service_name = str(row.get("MeterCategory") or row.get("ServiceName") or "Azure")
    billed = float(
        row.get("CostInBillingCurrency") or row.get("PreTaxCost") or row.get("Cost") or 0.0
    )
    effective = float(row.get("EffectiveCost") or row.get("AmortizedCost") or billed)
    list_cost = float(row.get("UnitPrice") or 0.0) * float(row.get("Quantity") or 0.0) or billed

    return FocusCostRecord(
        provider_name="AZURE",
        billing_account_id=str(row.get("BillingAccountId") or "az-billing-001"),
        sub_account_id=str(row.get("SubscriptionId") or "00000000-0000-0000-0000-000000000000"),
        region_id=str(row.get("ResourceLocation") or "southeastasia"),
        service_name=service_name,
        service_category=_infer_category(service_name),
        resource_id=str(row.get("ResourceId") or row.get("InstanceId") or "unknown"),
        resource_name=str(row.get("ResourceName") or row.get("ResourceId") or "unknown").split(
            "/"
        )[-1],
        charge_category=str(row.get("ChargeType") or "Usage"),
        pricing_category=str(row.get("PricingModel") or "OnDemand"),
        billed_cost=round(billed, 6),
        effective_cost=round(effective, 6),
        list_cost=round(list_cost, 6),
        consumed_quantity=float(row.get("Quantity") or 0.0),
        consumed_unit=str(row.get("UnitOfMeasure") or "Hours"),
        billing_currency=str(row.get("BillingCurrency") or "USD"),
        charge_period_start=_parse_dt(row.get("Date") or row.get("BillingPeriodStartDate")),
        charge_period_end=_parse_dt(row.get("Date") or row.get("BillingPeriodEndDate")),
        owner=owner,
        cost_center=cost_center,
        env=env,
        app=app,
        tags_json=tags,
    )


def parse_gcp_billing_row(row: dict[str, Any]) -> FocusCostRecord:
    """Normalize one GCP BigQuery Billing Export row into FOCUS 1.0."""
    raw_labels = row.get("labels") or []
    tags: dict[str, Any] = {}
    if isinstance(raw_labels, list):
        for entry in raw_labels:
            if isinstance(entry, dict) and "key" in entry:
                tags[str(entry["key"])] = entry.get("value")
    elif isinstance(raw_labels, dict):
        tags.update(raw_labels)

    owner, cost_center, env, app = _extract_governance_dims(tags)
    service_obj = row.get("service") or {}
    service_name = str(
        service_obj.get("description") if isinstance(service_obj, dict) else row.get("service")
    )
    location_obj = row.get("location") or {}
    region = str(
        location_obj.get("region")
        if isinstance(location_obj, dict)
        else row.get("region") or "asia-southeast1"
    )
    project_obj = row.get("project") or {}
    sub_account = str(
        project_obj.get("id") if isinstance(project_obj, dict) else row.get("project_id") or "gcp"
    )
    resource_obj = row.get("resource") or {}
    resource_id = str(
        resource_obj.get("global_name")
        or resource_obj.get("name")
        or row.get("resource_id")
        or "unknown"
    )
    usage_obj = row.get("usage") or {}
    qty = float(
        (usage_obj.get("amount") if isinstance(usage_obj, dict) else row.get("quantity")) or 0.0
    )
    unit = str(
        (usage_obj.get("unit") if isinstance(usage_obj, dict) else row.get("unit")) or "seconds"
    )

    billed = float(row.get("cost") or 0.0)
    credits_list = row.get("credits") or []
    credit_sum = sum(float(c.get("amount", 0.0)) for c in credits_list if isinstance(c, dict))
    effective = round(billed + credit_sum, 6)
    list_cost = float((row.get("price") or {}).get("effective_price") or billed)

    return FocusCostRecord(
        provider_name="GCP",
        billing_account_id=str(row.get("billing_account_id") or "gcp-billing-001"),
        sub_account_id=sub_account,
        region_id=region,
        service_name=service_name,
        service_category=_infer_category(service_name),
        resource_id=resource_id,
        resource_name=resource_id.split("/")[-1],
        charge_category=str(row.get("cost_type") or "Usage").title(),
        pricing_category=str(row.get("pricing_category") or "Standard"),
        billed_cost=round(billed, 6),
        effective_cost=effective,
        list_cost=round(list_cost, 6),
        consumed_quantity=qty,
        consumed_unit=unit,
        billing_currency=str(row.get("currency") or "USD"),
        charge_period_start=_parse_dt(row.get("usage_start_time")),
        charge_period_end=_parse_dt(row.get("usage_end_time")),
        owner=owner,
        cost_center=cost_center,
        env=env,
        app=app,
        tags_json=tags,
    )


def ingest_from_source(
    source: str,
    records: list[dict[str, Any]],
    csv_content: str | None = None,
) -> list[FocusCostRecord]:
    """Parse JSON dicts or CSV payloads into normalized FocusCostRecord objects."""
    rows = list(records)
    if csv_content:
        reader = csv.DictReader(io.StringIO(csv_content.strip()))
        rows.extend(dict(r) for r in reader)

    if source == "aws_cur":
        return [parse_aws_cur_row(r) for r in rows]
    if source == "azure_export":
        return [parse_azure_cost_row(r) for r in rows]
    if source == "gcp_bigquery":
        return [parse_gcp_billing_row(r) for r in rows]
    raise ValueError(f"Unsupported FinOps billing source: {source!r}")
