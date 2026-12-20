"""FinOps cost aggregation, idle waste heuristics, month-end forecasting, and budget alerts."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from services.shared.models import CloudResource, FocusCostRecord


def summarize_costs(
    records: list[FocusCostRecord],
    *,
    group_by: str = "owner",
) -> dict[str, Any]:
    """Aggregate normalized FOCUS costs across teams, services, clouds, or environments."""
    allowed_dims = {"owner", "cost_center", "service_name", "provider_name", "env", "app"}
    dim = group_by if group_by in allowed_dims else "owner"

    grouped_effective: dict[str, float] = defaultdict(float)
    grouped_billed: dict[str, float] = defaultdict(float)
    for rec in records:
        key = str(getattr(rec, dim, "unknown"))
        grouped_effective[key] += rec.effective_cost
        grouped_billed[key] += rec.billed_cost

    total_effective = round(sum(grouped_effective.values()), 2)
    total_billed = round(sum(grouped_billed.values()), 2)
    breakdown = [
        {
            "key": k,
            "effective_cost_usd": round(grouped_effective[k], 2),
            "billed_cost_usd": round(grouped_billed[k], 2),
            "share_percent": round((grouped_effective[k] / total_effective) * 100.0, 2)
            if total_effective > 0
            else 0.0,
        }
        for k in sorted(grouped_effective, key=lambda x: grouped_effective[x], reverse=True)
    ]

    return {
        "group_by": dim,
        "line_item_count": len(records),
        "total_effective_usd": total_effective,
        "total_billed_usd": total_billed,
        "discount_savings_usd": round(max(0.0, total_billed - total_effective), 2),
        "breakdown": breakdown,
    }


def detect_idle_waste(
    records: list[FocusCostRecord],
    inventory: list[CloudResource],
) -> dict[str, Any]:
    """Identify idle, unattached, or unallocated cloud spend."""
    findings: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for res in inventory:
        meta = res.metadata_json or {}
        if meta.get("unattached") is True or float(meta.get("cpu_utilization_7d", 100.0)) < 2.0:
            est_monthly = float(meta.get("monthly_cost_usd", 45.0))
            seen_ids.add(res.resource_id)
            findings.append(
                {
                    "resource_id": res.resource_id,
                    "cloud": res.cloud,
                    "owner": res.owner,
                    "reason": (
                        "Unattached storage/network resource"
                        if meta.get("unattached")
                        else "Near-zero 7-day CPU utilization (< 2%)"
                    ),
                    "estimated_monthly_savings_usd": round(est_monthly, 2),
                }
            )

    for rec in records:
        if rec.resource_id in seen_ids:
            continue
        is_idle_compute = (
            rec.service_category == "Compute"
            and rec.consumed_quantity == 0.0
            and rec.effective_cost > 0.0
        )
        is_unallocated = rec.owner == "unallocated" and rec.effective_cost >= 25.0
        if is_idle_compute or is_unallocated:
            seen_ids.add(rec.resource_id)
            findings.append(
                {
                    "resource_id": rec.resource_id,
                    "cloud": rec.provider_name.lower(),
                    "owner": rec.owner,
                    "reason": (
                        "Untagged / unallocated cost item exceeding $25"
                        if is_unallocated
                        else "Provisioned compute incurring cost with zero recorded usage"
                    ),
                    "estimated_monthly_savings_usd": round(rec.effective_cost, 2),
                }
            )

    total_savings = round(sum(f["estimated_monthly_savings_usd"] for f in findings), 2)
    return {
        "waste_count": len(findings),
        "potential_monthly_savings_usd": total_savings,
        "items": findings,
    }


def forecast_month_end(
    records: list[FocusCostRecord],
    *,
    elapsed_days: int = 15,
    total_days_in_month: int = 30,
    monthly_budget_usd: float = 10000.0,
) -> dict[str, Any]:
    """Forecast full-month spend linearly from MTD normalized effective cost."""
    safe_elapsed = max(1, min(elapsed_days, total_days_in_month))
    mtd = sum(r.effective_cost for r in records)
    daily_rate = mtd / safe_elapsed
    projected = daily_rate * total_days_in_month
    variance = projected - monthly_budget_usd

    return {
        "elapsed_days": safe_elapsed,
        "total_days_in_month": total_days_in_month,
        "mtd_effective_usd": round(mtd, 2),
        "daily_burn_rate_usd": round(daily_rate, 2),
        "forecast_month_end_usd": round(projected, 2),
        "monthly_budget_usd": round(monthly_budget_usd, 2),
        "projected_variance_usd": round(variance, 2),
        "budget_utilization_percent": round((projected / monthly_budget_usd) * 100.0, 2)
        if monthly_budget_usd > 0
        else 0.0,
    }


def evaluate_budget_alerts(
    records: list[FocusCostRecord],
    *,
    budgets_by_cost_center: dict[str, float],
    elapsed_days: int = 15,
    total_days_in_month: int = 30,
) -> list[dict[str, Any]]:
    """Generate warning (>= 80%) and critical (>= 100%) alerts per cost_center."""
    safe_elapsed = max(1, min(elapsed_days, total_days_in_month))
    spend_by_cc: dict[str, float] = defaultdict(float)
    for rec in records:
        spend_by_cc[rec.cost_center] += rec.effective_cost

    alerts: list[dict[str, Any]] = []
    for cc, budget in budgets_by_cost_center.items():
        if budget <= 0:
            continue
        mtd = spend_by_cc.get(cc, 0.0)
        projected = (mtd / safe_elapsed) * total_days_in_month
        ratio_pct = round((projected / budget) * 100.0, 2)
        if ratio_pct >= 100.0:
            severity = "CRITICAL"
        elif ratio_pct >= 80.0:
            severity = "WARNING"
        else:
            continue
        alerts.append(
            {
                "cost_center": cc,
                "severity": severity,
                "mtd_spend_usd": round(mtd, 2),
                "projected_month_end_usd": round(projected, 2),
                "monthly_budget_usd": round(budget, 2),
                "projected_utilization_percent": ratio_pct,
            }
        )
    return alerts
