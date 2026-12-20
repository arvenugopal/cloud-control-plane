# Runbook: Investigating and Resolving Infrastructure Drift

## Scope
Describes how platform teams triage and remediate configuration drift detected by the scheduled drift checker (`services/inventory/drift_checker.py`) running across `envs/{aws,azure,gcp}/{dev,stage,prod}/`.

## 1. Detect & Inspect Drift
Query drifted resources or environments via REST API or MCP tool:
```bash
curl -H "Authorization: Bearer $TOKEN" \
  "https://inventory.internal/api/v1/drift?status=drifted"
```
Or via the `get_drift_report` MCP tool in an authorized agent session. Each record lists `environment`, `cloud`, `drifted_resources`, `plan_exit_code` (`2` indicates drift), and `detected_at`.

## 2. Classify the Root Cause
1. **Manual console emergency fix (intentional):** An engineer altered a security group, SKU, or firewall rule directly in the AWS/Azure/GCP console during an incident.
   - *Action:* Codify the intended configuration change into `envs/<cloud>/<env>/` or `modules/<cloud>/`, open a pull request, and run the normal CI pipeline until `terraform plan` shows zero diff.
2. **Unauthorized out-of-band modification (unintended / policy violation):** Public storage access toggled on, encryption disabled, or tags deleted outside Git.
   - *Action:* **Do not edit code to match the console.** Immediately run the environment's native CI/CD pipeline (`CodePipeline` / `Azure Pipelines` / `Cloud Build`) so `Plan` generates a remediation diff, inspect the `tfplan.sha256` digest, approve, and let `Apply` revert the resource to compliant state.
3. **Cloud provider default attribute mutation (benign):** Provider added a computed default attribute.
   - *Action:* Pin the default explicitly in the Terraform resource block or add a justified `lifecycle { ignore_changes = [...] }` block backed by an ADR comment.

## 3. Post-Remediation Verification
1. Confirm the next drift checker run returns `plan_exit_code = 0` (`status = in_sync`).
2. Confirm OPA compliance score in `finops`/`inventory` returns `100%` compliant for the affected environment.
3. Link the drift incident ID in the corresponding pull request description for audit traceability.
