"""Offline end-to-end demonstration runner for cloud-control-plane."""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.finops.app import create_app as create_finops_app  # noqa: E402
from services.inventory.app import create_app as create_inventory_app  # noqa: E402
from services.shared.config import Settings  # noqa: E402


def _create_ephemeral_token_and_jwks() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk["kid"] = "demo-key"
    jwk["alg"] = "RS256"
    jwk["use"] = "sig"
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": "demo-platform-operator",
            "iss": "https://idp.controlplane.local",
            "aud": "cloud-control-plane-api",
            "iat": now,
            "exp": now + 600,
            "scope": "platform:read platform:write agent:query",
            "roles": ["platform-operator"],
            "client_id": "demo-cli",
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "demo-key"},
    )
    return str(token), json.dumps({"keys": [jwk]})


def run_offline_demo(output_dir: Path | None = None) -> dict[str, Any]:
    """Execute full multi-cloud inventory, FOCUS FinOps, drift, MCP, and compliance flow."""
    sample_dir = REPO_ROOT / "demo/sample_data"
    out_dir = output_dir or (REPO_ROOT / "demo/output")
    out_dir.mkdir(parents=True, exist_ok=True)

    token, jwks_json = _create_ephemeral_token_and_jwks()
    headers = {"Authorization": f"Bearer {token}"}

    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings(
            database_url=f"sqlite:///{Path(tmp) / 'demo_ccp.db'}",
            oidc_jwks_json=jwks_json,
            auth_required=True,
            default_monthly_budget_usd=3000.0,
        )
        inv_app = create_inventory_app(settings)
        fin_app = create_finops_app(settings)

        with TestClient(inv_app) as inv_client, TestClient(fin_app) as fin_client:
            # 1. Sync multi-cloud inventory
            inv_payload = json.loads((sample_dir / "inventory_sample.json").read_text())
            sync_res = inv_client.post("/api/v1/resources/sync", headers=headers, json=inv_payload)
            sync_res.raise_for_status()

            # 2. Ingest AWS CUR 2.0, Azure Cost Export, and GCP BigQuery billing exports
            aws_csv = (sample_dir / "aws_cur_sample.csv").read_text()
            azure_rows = json.loads((sample_dir / "azure_cost_sample.json").read_text())
            gcp_rows = json.loads((sample_dir / "gcp_billing_sample.json").read_text())

            fin_client.post(
                "/api/v1/finops/ingest",
                headers=headers,
                json={"source": "aws_cur", "csv_content": aws_csv},
            ).raise_for_status()
            fin_client.post(
                "/api/v1/finops/ingest",
                headers=headers,
                json={"source": "azure_export", "records": azure_rows},
            ).raise_for_status()
            fin_client.post(
                "/api/v1/finops/ingest",
                headers=headers,
                json={"source": "gcp_bigquery", "records": gcp_rows},
            ).raise_for_status()

            costs = fin_client.get(
                "/api/v1/finops/costs?group_by=provider_name", headers=headers
            ).json()
            waste = fin_client.get("/api/v1/finops/waste", headers=headers).json()
            forecast = fin_client.get(
                "/api/v1/finops/forecast?elapsed_days=15&total_days_in_month=30",
                headers=headers,
            ).json()

            # 3. Record sample Terraform plan drift
            eks_arn = "arn:aws:eks:ap-southeast-1:222222222222:cluster/ccp-prod-eks"
            drift = inv_client.post(
                "/api/v1/drift",
                headers=headers,
                json={
                    "cloud": "aws",
                    "env": "prod",
                    "plan_exit_code": 2,
                    "plan_json": {
                        "resource_changes": [
                            {
                                "address": eks_arn,
                                "type": "aws_eks_cluster",
                                "change": {"actions": ["update"]},
                            }
                        ]
                    },
                },
            ).json()

            # 4. Generate OPA compliance JSON & HTML reports
            fixtures_dir = REPO_ROOT / "policy/opa/fixtures"
            c_plan = json.loads((fixtures_dir / "compliant_plan.json").read_text())
            nc_plan = json.loads((fixtures_dir / "non_compliant_plan.json").read_text())
            comp_json = inv_client.post(
                "/api/v1/compliance/report?output_format=json",
                headers=headers,
                json={"plans": [c_plan, nc_plan]},
            ).json()
            comp_html = inv_client.post(
                "/api/v1/compliance/report?output_format=html",
                headers=headers,
                json={"plans": [c_plan, nc_plan]},
            ).text

            (out_dir / "compliance_report.json").write_text(
                json.dumps(comp_json, indent=2), encoding="utf-8"
            )
            (out_dir / "compliance_report.html").write_text(comp_html, encoding="utf-8")

            # 5. Query MCP server as an authorized AI agent
            mcp_inv = inv_client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 101,
                    "method": "tools/call",
                    "params": {"name": "query_inventory", "arguments": {"env": "prod"}},
                },
            ).json()

            return {
                "synced_resources": sync_res.json()["synced"],
                "costs": costs,
                "waste": waste,
                "forecast": forecast,
                "drift": drift,
                "compliance_percent": comp_json["compliance_percent"],
                "mcp_inventory_count": json.loads(
                    mcp_inv["result"]["content"][0]["text"]
                )["count"],
            }


if __name__ == "__main__":
    summary = run_offline_demo()
    print(json.dumps(summary, indent=2))
