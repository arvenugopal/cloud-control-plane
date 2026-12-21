# Cloud Control Plane (`cloud-control-plane`)

## Product Statement

- **What it is:** One control plane for a company that runs on AWS, Azure and GCP at the same time.
- **Problem it solves:** Each cloud is set up differently, costs are spread across three bills, rules like tagging and encryption are enforced unevenly, and teams wait days for a database or cluster.
- **Who uses it:** Platform and cloud teams (build and govern), application teams (self-service), finance and FinOps (cost), security and audit (compliance).
- **What it does:**
  - Creates secure, standard landing zones on all three clouds from one set of inputs.
  - Lets teams order databases, storage and clusters in minutes, the same way on every cloud.
  - Shows all cloud cost in one view per team and service, finds waste and forecasts the month.
  - Enforces the same security and tagging rules everywhere and reports who is compliant.
  - Keeps one live inventory of everything running and alerts when it drifts from the code.
  - Gives other tools (the developer portal, AI agents) an API to ask "what runs where, what does it cost, is it compliant".
- **Outcomes to measure:** Time to provision (days to minutes), percent of resources compliant, cloud cost saved per month, drift incidents found.
- **Out of scope:** Application code, end-user apps, billing or invoicing.

---

## Description & Objective

**Description:** `cloud-control-plane` is an open-source (Apache 2.0) multi-cloud management monorepo uniting standardized Terraform landing zones (`AWS`, `Azure`, `GCP`), portable Crossplane self-service claims (`XDatabase`, `XBucket`, `XCluster`), FOCUS 1.0 FinOps analytics, OPA/Conftest & Kyverno compliance guardrails, configuration drift detection, Backstage developer portal entities, and native per-cloud CI/CD pipelines with cryptographic plan-hash approval gates.

**Objective:** Replace slow, fragmented, manually governed multi-cloud infrastructure operations with a deterministic platform that deploys each cloud via its native CI/CD (`AWS CodePipeline V2`, `Azure Pipelines`, `GCP Cloud Build + Cloud Deploy`) while exposing unified REST & Model Context Protocol (MCP) APIs for human operators, Backstage, and AI agents.

---

## Quick Start

### Option A: Zero-Cloud Local Demo (Python only, no Docker or cloud account needed)

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# Run automated unit, integration, OPA/Kyverno structure, and Crossplane checks
.venv/bin/pytest -v

# Execute the end-to-end offline multi-cloud demo
sh demo/run_demo.sh
```

What `demo/run_demo.sh` runs in seconds:
1. Syncs multi-cloud inventory (`AWS`, `Azure`, `GCP`) via OIDC-protected `/api/v1/resources/sync`.
2. Normalizes synthetic AWS CUR 2.0 CSV, Azure Cost Management JSON, and GCP BigQuery billing JSON (including CUD credits) into the FOCUS 1.0 schema.
3. Computes cost breakdowns by cloud/owner, detects unattached disk and untagged EC2 waste, forecasts month-end spend, and checks budget thresholds.
4. Evaluates Terraform plans for drift and OPA compliance, writing JSON and XSS-escaped HTML reports into `demo/output/`.
5. Queries the authenticated MCP JSON-RPC endpoint (`POST /mcp` -> `query_inventory`).

### Option B: Full Local Container + Emulator + Kubernetes (`kind`) Stack

```bash
# Start Postgres 16, LocalStack (AWS), Azurite (Azure), fake-gcs-server (GCP), Inventory & FinOps APIs
docker compose -f demo/docker-compose.yml up --build -d

# Optionally spin up the local 2-node Kubernetes cluster and apply Kyverno/Crossplane policies
kind create cluster --config demo/kind-config.yaml
kubectl apply -f policy/kyverno/
```

---

## Inventory API Pagination

`GET /api/v1/resources` accepts optional `limit` and `offset` query parameters:

| Parameter | Accepted values | Default |
|---|---|---|
| `limit` | Integer from 1 to 1000 | All matching resources (existing behaviour) |
| `offset` | Integer from 0 to 9223372036854775807 | 0 |

For example, `/api/v1/resources?cloud=aws&limit=25&offset=0` returns the first
25 matching resources. Request `offset=25` for the next page, keeping the same
filters and limit. Filtering happens before pagination, results remain ordered
by descending resource ID, and the response remains a JSON array. An offset past
the last match returns `[]`; invalid pagination values return HTTP 422.

The endpoint still requires a bearer token with `platform:read` scope. This is
offset pagination, not an opaque cursor or a snapshot: concurrent insertions or
deletions can shift items between page requests.

---

## Architecture Summary

```mermaid
flowchart TB
    PTEAM["Platform & Cloud Teams"] -->|Modules & Guardrails| CCP["Cloud Control Plane\n(Terraform, Crossplane, FinOps FOCUS, Inventory + MCP, OPA/Kyverno)"]
    ATEAM["App Teams (Backstage)"] -->|XDatabase / XBucket / XCluster PR| CCP
    AGENTS["AI Agents (OIDC / MCP)"] -->|JSON-RPC 2.0 + Bearer JWT| CCP

    CCP -->|CodeConnections + CodePipeline V2 + EKS| AWS["AWS"]
    CCP -->|Azure Pipelines + WIF + AKS| AZ["Azure"]
    CCP -->|Cloud Build 2nd Gen + Cloud Deploy + GKE| GCP["GCP"]
```

- Full C4 Context, Container, and AWS/Azure/GCP native deployment diagrams: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- Architecture Decision Records:
  - [`ADR-001`](docs/adr/ADR-001-crossplane-vs-terraform.md): Crossplane vs Terraform-only boundary
  - [`ADR-002`](docs/adr/ADR-002-focus-cost-schema.md): FOCUS 1.0 canonical multi-cloud cost schema
  - [`ADR-003`](docs/adr/ADR-003-plan-hash-approval.md): SHA-256 plan-hash approval guarantee
- Operational Runbooks:
  - [`onboarding-team.md`](docs/runbooks/onboarding-team.md), [`rotating-keys.md`](docs/runbooks/rotating-keys.md), [`handling-drift.md`](docs/runbooks/handling-drift.md)

### Native Per-Cloud CI/CD Summary

| Capability | AWS (`pipelines/aws/`) | Azure (`pipelines/azure/`) | GCP (`pipelines/gcp/`) |
|---|---|---|---|
| **Source** | GitHub via AWS CodeConnections | GitHub / Azure Repos | GitHub via 2nd-gen Cloud Build repo |
| **Validate** | CodeBuild (`fmt`, `validate`, `tflint`, `checkov`, `conftest`) | Azure Pipelines template stage | Cloud Build (`cloudbuild-validate.yaml`) |
| **Plan & Hash** | Save `tfplan.bin` + `tfplan.sha256` to S3 | Publish `tfplan-<env>` + digest artifact | Save `tfplan.bin` + digest to versioned GCS |
| **Approval & Apply** | CodePipeline Manual Approval → `verify_plan_hash.sh` | Environment checks (`stage`, `prod`) → `verify_plan_hash.sh` | Approval trigger / Cloud Deploy `requireApproval` → `verify_plan_hash.sh` |
| **Services Deploy** | ECR (Trivy + cosign) → Helm on EKS | ACR (Trivy + cosign) → Helm on AKS | Artifact Registry → Cloud Deploy + Skaffold on GKE |

---

## Demo Procedures

1. **Test Plan-Hash Tamper Rejection:**
   Run `.venv/bin/pytest tests/unit/test_m5_pipelines_and_backstage.py -k plan_hash -v` to observe [verify_plan_hash.sh](pipelines/common/verify_plan_hash.sh) verify an approved plan binary and abort non-zero when mutated.
2. **Test OIDC Enforcement & MCP Agent Queries:**
   Run `.venv/bin/pytest tests/integration/test_m4_apis_and_mcp.py -v` to verify missing/expired/insufficient-scope JWT rejection and end-to-end REST + MCP calls.
3. **Inspect Compliance HTML Report:**
   Execute `sh demo/run_demo.sh` and open `demo/output/compliance_report.html` to view per-cloud compliance percentages and rule findings.

---

## Find non-compliant resources by team

Send this JSON-RPC request to `POST /mcp` with a bearer token that has the
`agent:query` scope. The tool takes no arguments.

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {"name": "get_non_compliant_resources", "arguments": {}}
}
```

Parse `result.content[0].text` as JSON to get resource IDs grouped by owner and cloud.
Only inventory rows with `compliant=false` appear. For example, one team might own
resources in two clouds.

```json
{"by_owner": {"payments": {"aws": ["bucket-a", "bucket-z"], "gcp": ["bucket-b"]}}}
```

If there are no matches, the tool returns `{"by_owner": {}}`.

## Community & Contributing

Licensed under **Apache License 2.0** ([`LICENSE`](LICENSE)). See [`CONTRIBUTING.md`](CONTRIBUTING.md), [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md), and the starter issues list in [`docs/good-first-issues.md`](docs/good-first-issues.md). All fixtures use sample synthetic data only. Controls not yet built are listed in [`docs/known-gaps.md`](docs/known-gaps.md).
