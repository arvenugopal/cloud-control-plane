# `cloud-control-plane` — Demo Guide

> **Reference Build:** All demo runs use synthetic cost, inventory, and Terraform plan fixtures. No cloud account or credentials are required.

---

## 1. 2-Minute Offline CLI & Compliance Report Demo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
sh demo/run_demo.sh
```

### What Happens During `demo/run_demo.sh`
1. **Inventory Sync:** Registers synthetic AWS, Azure, and GCP resources behind OIDC `/api/v1/resources/sync`.
2. **FOCUS 1.0 FinOps Normalization:** Ingests AWS CUR 2.0, Azure Cost Management, and GCP BigQuery export fixtures into a unified FOCUS schema (`$1,725.00` MTD effective spend, `$3,450.00` forecast).
3. **Waste Detection:** Flags idle/unattached resources (`$143.00/mo` potential savings).
4. **Drift & Policy Evaluation:** Evaluates Terraform plans against OPA guardrails (`CCP-REGION`, `CCP-TAGS`, `CCP-ENC`, `CCP-PUB`).
5. **MCP Agent Query:** Queries `POST /mcp` (`query_inventory`) as an AI agent client.
6. **Compliance Report:** Writes JSON and XSS-escaped HTML reports to `demo/output/`.

Open the generated HTML report in your browser:

```bash
open demo/output/compliance_report.html
```

---

## 2. Verification & Governance Checks

```bash
# Run full unit & integration test suite (49 tests)
.venv/bin/pytest -v

# Test SHA-256 plan-hash tamper rejection (blocks apply if plan mutates after approval)
.venv/bin/pytest tests/unit/test_m5_pipelines_and_backstage.py -k plan_hash -v

# Test OIDC JWT enforcement & MCP inventory queries
.venv/bin/pytest tests/integration/test_m4_apis_and_mcp.py -v
```

---

## 3. Full Container + Cloud Emulators + `kind` Demo

When Docker Desktop and `kind` are installed:

```bash
# Start Postgres 16, LocalStack (AWS), Azurite (Azure), fake-gcs-server (GCP), Inventory & FinOps APIs
docker compose -f demo/docker-compose.yml up --build -d

# Spin up a local 2-node Kubernetes cluster and apply Kyverno policies
kind create cluster --config demo/kind-config.yaml
kubectl apply -f policy/kyverno/
```

---

## 4. Connected 3-Repo Demo Flow

1. Run `sh demo/run_demo.sh` here to generate FinOps & compliance telemetry.
2. Open [`ai-dev-portal`](https://github.com/arvenugopal/ai-dev-portal) (`http://localhost:7007`) to view cloud costs & compliance inside the developer catalog.
3. Open [`agent-platform`](https://github.com/arvenugopal/agent-platform) (`http://localhost:8000`) to run the `cost-optimiser` network against `cloud-control-plane` data.
