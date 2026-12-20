# ADR-002: Canonical FinOps Cost Model Using FOCUS 1.0 Schema

- **Status:** Accepted
- **Date:** 2026-12-20
- **Decision Makers:** Platform & FinOps Engineering

## Context

Each cloud exports billing telemetry in an incompatible native schema:
- AWS Cost and Usage Reports 2.0 (CUR 2.0 / Athena Parquet & CSV) uses `line_item_*`, `bill_*`, and nested `resource_tags_*` maps.
- Azure Cost Management Exports emit `CostInBillingCurrency`, `MeterCategory`, `ResourceGroup`, and JSON `Tags`.
- GCP Cloud Billing Export to BigQuery emits `cost`, `credits`, `service.description`, `sku.description`, and repeated `labels` key/value structs.

Reporting monthly cost per `team`, `cost_center`, `env`, and `app` or running cross-cloud waste detection against three separate raw formats duplicates business logic and breaks whenever a cloud provider renames export columns.

## Decision

Standardize on the Linux Foundation **FOCUS 1.0 (FinOps Open Cost and Usage Specification)** data model stored inside PostgreSQL (`focus_cost_line_items` table), implemented in `services/shared/models.py` and populated by dedicated provider normalizers in `services/finops/ingesters/`.

Every normalized row records:
- Canonical provider/account metadata (`provider_name`, `billing_account_id`, `sub_account_id`, `region_id`)
- Canonical classification (`service_name`, `service_category`, `charge_category`, `pricing_category`)
- Standardized cost measures (`billed_cost`, `effective_cost`, `list_cost`, `consumed_quantity`, `consumed_unit`, `billing_currency`)
- Flattened governance dimensions extracted from resource tags/labels (`owner`, `cost_center`, `env`, `app`) alongside unmapped JSON tags.

## Consequences

- **Positive:** One SQL query engine drives Backstage Cost Cards, month-end linear/weighted forecasts, budget threshold alerts, and idle waste heuristics regardless of cloud provider.
- **Positive:** External tools and AI agents query a single REST/MCP contract instead of learning AWS, Azure, and GCP billing dialects.
- **Trade-off:** Ingestion adapters must explicitly map promotional credits, savings plans / CUDs / reservations (`EffectiveCost` vs `BilledCost`), and missing resource tags (`unallocated` bucket).
