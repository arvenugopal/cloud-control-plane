# Good First Issues

The following 10 well-scoped starter issues are tracked for `cloud-control-plane` (and mirrored as GitHub issues labelled `good first issue`):

1. **Crossplane (`XBucket`): Add immutable object lock toggle across AWS S3, Azure Blob, and GCS**
   - Expose `objectLockEnabled: boolean` in `crossplane/xrds/xbucket-definition.yaml` and wire it cleanly into all three compositions.
2. **OPA Guardrails: Flag AWS RDS instances missing `backup_retention_period >= 7`**
   - Add a `warn` or `deny` rule for production environments in `policy/opa/terraform_guardrails.rego` with unit test fixtures.
3. **GCP Landing Zone (`modules/gcp`): Expose `deletion_protection` variable in common env overrides**
   - Allow `dev` environments to disable deletion protection explicitly while forcing `true` in `prod`.
4. **FinOps Waste Finder (`services/finops`): Detect idle unattached NAT Gateways and static Public IPs**
   - Extend the idle resource detector in `services/finops/` to flag unattached EIPs / NAT Gateways with monthly savings estimate.
5. **Inventory API (`services/inventory`): Add `cost_center` and `drift_status` query filters to `/api/v1/resources`**
   - Support optional `cost_center` and `drifted=true` filters with SQLite/PostgreSQL index-friendly predicates and tests.
6. **Inventory MCP Server (`services/inventory`): Add `get_non_compliant_resources` MCP tool**
   - Expose an MCP tool enabling agents to query non-compliant resources grouped by `owner` and `cloud`.
7. **Kyverno Guardrails (`policy/kyverno`): Require `PodDisruptionBudget` check annotation for `prod` StatefulSets**
   - Add a `ClusterPolicy` in `Validate`/`Audit` mode plus `kyverno test` fixture cases under `policy/kyverno/tests/`.
8. **Backstage Scaffolder: Add `region` dropdown validation against allowed platform regions**
   - Restrict the `request-resource` template `region` enum to match the exact allowlist in `policy/opa/terraform_guardrails.rego`.
9. **Native CI/CD (`pipelines/azure`): Publish Checkov and Conftest results as JUnit test reports**
   - Update `pipelines/azure/templates/validate-template.yml` with `PublishTestResults@2` for JUnit XML output.
10. **Sample FOCUS Data (`demo/sample_data`): Add multi-currency Spot/Preemptible compute usage fixture**
    - Add synthetic AWS Spot, Azure Spot, and GCP Spot VM billing lines to validate FOCUS `ChargeCategory` normalization.
