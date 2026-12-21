"""Multi-cloud Terraform & Kubernetes policy compliance evaluator and HTML/JSON reporter."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from jinja2 import Environment, select_autoescape

REQUIRED_TAGS = ("owner", "cost_center", "env", "app")

ALLOWED_REGIONS = {
    "ap-southeast-1",
    "us-east-1",
    "eu-west-1",
    "southeastasia",
    "eastus",
    "westeurope",
    "asia-southeast1",
    "us-central1",
    "europe-west1",
}

TAGGABLE_AWS_AZURE = {
    "aws_vpc",
    "aws_subnet",
    "aws_s3_bucket",
    "aws_db_instance",
    "aws_eks_cluster",
    "aws_kms_key",
    "aws_secretsmanager_secret",
    "aws_ebs_volume",
    "aws_iam_role",
    "aws_cloudwatch_log_group",
    "aws_nat_gateway",
    "aws_security_group",
    "azurerm_resource_group",
    "azurerm_virtual_network",
    "azurerm_kubernetes_cluster",
    "azurerm_storage_account",
    "azurerm_postgresql_flexible_server",
    "azurerm_key_vault",
    "azurerm_log_analytics_workspace",
}

TAGGABLE_GCP_LABELS = {
    "google_storage_bucket",
    "google_container_cluster",
    "google_bigquery_dataset",
    "google_secret_manager_secret",
    "google_kms_crypto_key",
}


@dataclass(frozen=True)
class PolicyViolation:
    """Single compliance rule failure detected in a Terraform plan or cluster policy."""

    cloud: str
    resource_address: str
    resource_type: str
    rule_id: str
    severity: str
    message: str


@dataclass(frozen=True)
class ComplianceSummary:
    """Aggregated multi-cloud compliance metrics and findings."""

    generated_at: str
    total_checked: int
    passed: int
    failed: int
    compliance_percent: float
    by_cloud: dict[str, dict[str, int | float]]
    violations: list[dict[str, str]]


def _infer_cloud(resource_type: str) -> str:
    if resource_type.startswith("aws_"):
        return "aws"
    if resource_type.startswith("azurerm_"):
        return "azure"
    if resource_type.startswith("google_"):
        return "gcp"
    return "kubernetes"


def _extract_resource_tags(rtype: str, after: dict[str, Any]) -> dict[str, Any] | None:
    """Return tag/label dictionary for taggable Terraform resource types."""
    if rtype in TAGGABLE_AWS_AZURE:
        merged = dict(after.get("tags_all") or {})
        merged.update(after.get("tags") or {})
        return merged
    if rtype in TAGGABLE_GCP_LABELS:
        return dict(after.get("labels") or {})
    if rtype == "google_sql_database_instance":
        settings_list = after.get("settings") or []
        if settings_list and isinstance(settings_list, list):
            return dict(settings_list[0].get("user_labels") or {})
    return None


def _check_encryption_and_public_access(
    rtype: str,
    address: str,
    after: dict[str, Any],
) -> list[PolicyViolation]:
    """Validate encryption-at-rest and public-exposure guardrails for a resource."""
    violations: list[PolicyViolation] = []
    if rtype == "aws_db_instance" and after.get("storage_encrypted") is not True:
        violations.append(
            PolicyViolation(
                cloud="aws",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-ENC-001",
                severity="CRITICAL",
                message="RDS instance must set storage_encrypted = true",
            )
        )
    if rtype == "google_storage_bucket" and not after.get("encryption"):
        violations.append(
            PolicyViolation(
                cloud="gcp",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-ENC-002",
                severity="HIGH",
                message="GCS bucket must configure CMEK default_kms_key_name",
            )
        )
    if rtype == "azurerm_storage_account" and after.get("min_tls_version") != "TLS1_2":
        violations.append(
            PolicyViolation(
                cloud="azure",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-ENC-003",
                severity="HIGH",
                message="Azure Storage Account must set min_tls_version = TLS1_2",
            )
        )
    if rtype == "aws_s3_bucket_public_access_block":
        flags = (
            "block_public_acls",
            "block_public_policy",
            "ignore_public_acls",
            "restrict_public_buckets",
        )
        if not all(after.get(f) is True for f in flags):
            violations.append(
                PolicyViolation(
                    cloud="aws",
                    resource_address=address,
                    resource_type=rtype,
                    rule_id="CCP-PUB-001",
                    severity="CRITICAL",
                    message="S3 bucket public access block flags must all be true",
                )
            )
    if rtype == "aws_db_instance" and after.get("publicly_accessible") is True:
        violations.append(
            PolicyViolation(
                cloud="aws",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-PUB-002",
                severity="CRITICAL",
                message="RDS instance must not set publicly_accessible = true",
            )
        )
    if rtype == "azurerm_storage_account" and (
        after.get("allow_nested_items_to_be_public") is not False
        or after.get("public_network_access_enabled") is not False
    ):
        violations.append(
            PolicyViolation(
                cloud="azure",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-PUB-003",
                severity="CRITICAL",
                message="Azure Storage Account must disable public nested items & network access",
            )
        )
    if rtype == "google_storage_bucket" and after.get("public_access_prevention") != "enforced":
        violations.append(
            PolicyViolation(
                cloud="gcp",
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-PUB-004",
                severity="CRITICAL",
                message="GCS bucket must set public_access_prevention = enforced",
            )
        )
    return violations


def _evaluate_resource_change(rc: dict[str, Any]) -> list[PolicyViolation]:
    """Evaluate a single mutating Terraform resource_change block."""
    violations: list[PolicyViolation] = []
    rtype = str(rc.get("type", ""))
    address = str(rc.get("address", rtype))
    after: dict[str, Any] = rc.get("change", {}).get("after") or {}
    cloud = _infer_cloud(rtype)

    tags = _extract_resource_tags(rtype, after)
    if tags is not None:
        missing = [k for k in REQUIRED_TAGS if not str(tags.get(k, "") or "").strip()]
        if missing:
            violations.append(
                PolicyViolation(
                    cloud=cloud,
                    resource_address=address,
                    resource_type=rtype,
                    rule_id="CCP-TAGS-001",
                    severity="MEDIUM",
                    message=f"Missing required tags: {', '.join(missing)}",
                )
            )

    loc = str(after.get("location") or after.get("region") or "")
    if loc and loc not in ALLOWED_REGIONS:
        violations.append(
            PolicyViolation(
                cloud=cloud,
                resource_address=address,
                resource_type=rtype,
                rule_id="CCP-REGION-002",
                severity="HIGH",
                message=f"Disallowed region/location {loc!r}",
            )
        )

    violations.extend(_check_encryption_and_public_access(rtype, address, after))
    return violations


def evaluate_terraform_plan(plan_data: dict[str, Any]) -> tuple[int, list[PolicyViolation]]:
    """Evaluate Terraform plan JSON against the OPA guardrail rule set."""
    violations: list[PolicyViolation] = []
    changes = plan_data.get("resource_changes", [])
    checked = 0

    var_region = str(plan_data.get("variables", {}).get("region", {}).get("value", "") or "")
    if var_region and var_region not in ALLOWED_REGIONS:
        cloud = (
            "aws"
            if var_region.startswith(("ap-", "us-", "eu-")) and "-" in var_region
            else "multi"
        )
        violations.append(
            PolicyViolation(
                cloud=cloud,
                resource_address="variables.region",
                resource_type="input_variable",
                rule_id="CCP-REGION-001",
                severity="HIGH",
                message=f"Input variable region {var_region!r} is outside approved allowlist",
            )
        )

    for rc in changes:
        actions = set(rc.get("change", {}).get("actions", []))
        if not actions.intersection({"create", "update"}):
            continue
        checked += 1
        violations.extend(_evaluate_resource_change(rc))

    return checked, violations


def build_compliance_summary(plans: list[dict[str, Any]]) -> ComplianceSummary:
    """Aggregate compliance metrics across one or more Terraform plans."""
    total_checked = 0
    all_violations: list[PolicyViolation] = []
    per_cloud_checked: dict[str, int] = {"aws": 0, "azure": 0, "gcp": 0}
    per_cloud_failed_addrs: dict[str, set[str]] = {"aws": set(), "azure": set(), "gcp": set()}

    for plan in plans:
        checked, violations = evaluate_terraform_plan(plan)
        total_checked += checked
        all_violations.extend(violations)
        for rc in plan.get("resource_changes", []):
            if not set(rc.get("change", {}).get("actions", [])).intersection({"create", "update"}):
                continue
            cloud = _infer_cloud(str(rc.get("type", "")))
            if cloud in per_cloud_checked:
                per_cloud_checked[cloud] += 1
        for v in violations:
            if v.cloud in per_cloud_failed_addrs:
                per_cloud_failed_addrs[v.cloud].add(v.resource_address)

    failed_addresses = {
        v.resource_address for v in all_violations if v.resource_type != "input_variable"
    }
    failed = len(failed_addresses)
    passed = max(0, total_checked - failed)
    pct = round((passed / total_checked) * 100.0, 2) if total_checked else 100.0

    by_cloud: dict[str, dict[str, int | float]] = {}
    for cloud in ("aws", "azure", "gcp"):
        c_total = per_cloud_checked[cloud]
        c_fail = len(per_cloud_failed_addrs[cloud])
        c_pass = max(0, c_total - c_fail)
        c_pct = round((c_pass / c_total) * 100.0, 2) if c_total else 100.0
        by_cloud[cloud] = {
            "checked": c_total,
            "passed": c_pass,
            "failed": c_fail,
            "compliance_percent": c_pct,
        }

    return ComplianceSummary(
        generated_at=datetime.now(UTC).isoformat(),
        total_checked=total_checked,
        passed=passed,
        failed=failed,
        compliance_percent=pct,
        by_cloud=by_cloud,
        violations=[asdict(v) for v in all_violations],
    )


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Cloud Control Plane Compliance Report</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem; color: #111827; }
  table { border-collapse: collapse; width: 100%; margin-top: 1rem; }
  th, td { border: 1px solid #d1d5db; padding: 0.5rem 0.75rem; text-align: left; }
  th { background: #f3f4f6; }
  .badge-HIGH, .badge-CRITICAL { color: #b91c1c; font-weight: 700; }
  .badge-MEDIUM { color: #b45309; font-weight: 700; }
</style>
</head>
<body>
<h1>Multi-Cloud Policy Compliance Report</h1>
<p>Generated: {{ summary.generated_at }} |
   Overall Compliance: <strong>{{ summary.compliance_percent }}%</strong>
   ({{ summary.passed }}/{{ summary.total_checked }} passed)</p>
<h2>Per-Cloud Breakdown</h2>
<table>
  <thead>
    <tr><th>Cloud</th><th>Checked</th><th>Passed</th><th>Failed</th><th>Compliance %</th></tr>
  </thead>
  <tbody>
  {% for cloud, stats in summary.by_cloud.items() %}
    <tr>
      <td>{{ cloud | upper }}</td>
      <td>{{ stats.checked }}</td>
      <td>{{ stats.passed }}</td>
      <td>{{ stats.failed }}</td>
      <td>{{ stats.compliance_percent }}%</td>
    </tr>
  {% endfor %}
  </tbody>
</table>
<h2>Policy Violations ({{ summary.violations | length }})</h2>
<table>
  <thead><tr><th>Cloud</th><th>Rule</th><th>Severity</th><th>Resource</th><th>Message</th></tr></thead>
  <tbody>
  {% for v in summary.violations %}
    <tr>
      <td>{{ v.cloud }}</td>
      <td>{{ v.rule_id }}</td>
      <td class="badge-{{ v.severity }}">{{ v.severity }}</td>
      <td>{{ v.resource_address }}</td>
      <td>{{ v.message }}</td>
    </tr>
  {% endfor %}
  </tbody>
</table>
</body>
</html>
"""


def render_compliance_html(summary: ComplianceSummary) -> str:
    """Render an autoescaped HTML compliance report from a ComplianceSummary."""
    env = Environment(autoescape=select_autoescape(["html"]))
    template = env.from_string(_HTML_TEMPLATE)
    return template.render(summary=summary)
