"""Unit tests for Milestone 5 native multi-cloud CI/CD pipelines and Backstage integration."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_yaml_docs(path: Path) -> list[dict[str, Any]]:
    return [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if doc]


def test_plan_hash_verification_script_blocks_tampered_plan(tmp_path: Path) -> None:
    script = REPO_ROOT / "pipelines/common/verify_plan_hash.sh"
    assert script.is_file()

    plan_file = tmp_path / "tfplan.bin"
    plan_file.write_bytes(b"deterministic-plan-bytes-v1")
    digest = hashlib.sha256(plan_file.read_bytes()).hexdigest()
    hash_file = tmp_path / "tfplan.sha256"
    hash_file.write_text(f"{digest}  tfplan.bin\n", encoding="utf-8")

    ok = subprocess.run(
        ["bash", str(script), str(plan_file), str(hash_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0
    assert "Approved plan SHA-256 verified" in ok.stdout

    # Mutate plan binary after approval and verify apply gate aborts
    plan_file.write_bytes(b"tampered-plan-bytes-v2")
    tampered = subprocess.run(
        ["bash", str(script), str(plan_file), str(hash_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert tampered.returncode != 0
    assert "Plan hash mismatch" in tampered.stderr


def test_aws_azure_gcp_native_pipelines_and_terraform_variables() -> None:
    yaml_files = [
        REPO_ROOT / "pipelines/aws/buildspec-validate.yml",
        REPO_ROOT / "pipelines/aws/buildspec-plan.yml",
        REPO_ROOT / "pipelines/aws/buildspec-apply.yml",
        REPO_ROOT / "pipelines/aws/buildspec-verify.yml",
        REPO_ROOT / "pipelines/aws/buildspec-services.yml",
        REPO_ROOT / "pipelines/azure/templates/validate-steps.yml",
        REPO_ROOT / "pipelines/azure/templates/plan-steps.yml",
        REPO_ROOT / "pipelines/azure/templates/apply-steps.yml",
        REPO_ROOT / "pipelines/azure/azure-pipelines-infra.yml",
        REPO_ROOT / "pipelines/azure/azure-pipelines-services.yml",
        REPO_ROOT / "pipelines/gcp/cloudbuild-validate.yaml",
        REPO_ROOT / "pipelines/gcp/cloudbuild-plan.yaml",
        REPO_ROOT / "pipelines/gcp/cloudbuild-apply.yaml",
        REPO_ROOT / "pipelines/gcp/cloudbuild-services.yaml",
        REPO_ROOT / "pipelines/gcp/clouddeploy.yaml",
        REPO_ROOT / "pipelines/gcp/skaffold.yaml",
    ]
    for path in yaml_files:
        docs = _load_yaml_docs(path)
        assert len(docs) >= 1, f"Empty YAML in {path}"

    aws_tf = (REPO_ROOT / "pipelines/aws/terraform/main.tf").read_text(encoding="utf-8")
    assert "aws_codeconnections_connection" in aws_tf
    assert "codecommit" not in aws_tf.lower()
    assert 'pipeline_type  = "V2"' in aws_tf

    for apply_file in (
        REPO_ROOT / "pipelines/aws/buildspec-apply.yml",
        REPO_ROOT / "pipelines/azure/templates/apply-steps.yml",
        REPO_ROOT / "pipelines/gcp/cloudbuild-apply.yaml",
    ):
        assert "verify_plan_hash.sh" in apply_file.read_text(encoding="utf-8")

    for cloud in ("aws", "azure", "gcp"):
        tf_dir = REPO_ROOT / "pipelines" / cloud / "terraform"
        body = "".join(p.read_text(encoding="utf-8") for p in tf_dir.glob("*.tf"))
        assert body.count("{") == body.count("}")
        declared = set(re.findall(r'(?m)^variable\s+"([a-z0-9_]+)"', body))
        referenced = set(re.findall(r"\bvar\.([a-z0-9_]+)", body))
        assert declared == referenced, f"{tf_dir}: var mismatch {declared ^ referenced}"


def test_backstage_catalog_templates_plugins_and_techdocs() -> None:
    catalog_docs = _load_yaml_docs(REPO_ROOT / "backstage/catalog-info.yaml")
    kinds_and_names = {(d["kind"], d["metadata"]["name"]) for d in catalog_docs}
    expected = {
        ("System", "cloud-control-plane"),
        ("Component", "finops"),
        ("Component", "inventory"),
        ("API", "inventory-rest-api"),
        ("API", "finops-rest-api"),
        ("API", "control-plane-mcp-api"),
        ("Resource", "aws-prod-landing-zone"),
        ("Resource", "azure-prod-landing-zone"),
        ("Resource", "gcp-prod-landing-zone"),
    }
    assert expected <= kinds_and_names

    cards = _load_yaml_docs(REPO_ROOT / "backstage/plugins/entity-cards.yaml")[0]
    card_ids = {c["id"] for c in cards["spec"]["cards"]}
    assert card_ids == {"cost-card", "compliance-card", "drift-status-card"}

    req_tmpl = _load_yaml_docs(REPO_ROOT / "backstage/templates/request-resource/template.yaml")[0]
    env_tmpl = _load_yaml_docs(REPO_ROOT / "backstage/templates/add-environment/template.yaml")[0]
    assert req_tmpl["kind"] == "Template"
    assert env_tmpl["kind"] == "Template"

    mkdocs = _load_yaml_docs(REPO_ROOT / "backstage/mkdocs.yml")[0]
    assert "techdocs-core" in mkdocs["plugins"]
    assert (REPO_ROOT / "docs/ARCHITECTURE.md").is_file()
