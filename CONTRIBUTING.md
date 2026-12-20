# Contributing to Cloud Control Plane

We welcome contributions to `cloud-control-plane` under the Apache 2.0 license.

## Development Workflow

1. Fork the repository and create a topic branch from `main`.
2. Ensure zero real secrets, company names, customer data, or cloud account IDs are committed. Use sample fixtures only.
3. Keep cross-cloud contracts consistent:
   - Any input added to `modules/common/` must be mapped symmetrically in `modules/aws/`, `modules/azure/`, and `modules/gcp/`.
   - Any Crossplane XRD change (`XDatabase`, `XBucket`, `XCluster`) must preserve parity across all three cloud compositions.
4. Ensure all policy guardrails pass (`policy/opa/` and `policy/kyverno/`) for any Terraform or Kubernetes change.

## Local Test Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/mypy services
```

For Terraform modules and policies:

```bash
terraform fmt -check -recursive
terraform validate
tflint --recursive
checkov -d modules/
conftest test policy/opa/fixtures/compliant_plan.json -p policy/opa/
```

## Pull Request Checklist

- [ ] Tests added and passing (`pytest`, `opa test`, or `.tftest.hcl`)
- [ ] Mandatory tags (`owner`, `cost_center`, `env`, `app`) preserved on all new resource types
- [ ] Native CI/CD plan-hash verification steps left intact across AWS, Azure, and GCP pipelines
- [ ] Documentation or runbooks updated where operational behaviour changes
- [ ] Signed-off commits under Apache 2.0 (`git commit -s`)
