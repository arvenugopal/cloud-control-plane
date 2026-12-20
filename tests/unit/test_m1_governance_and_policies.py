"""Unit tests for Milestone 1 governance, ADRs, runbooks, OPA, and Kyverno policies."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_governance_and_docs_exist() -> None:
    expected_files = [
        "LICENSE",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        ".gitignore",
        ".github/ISSUE_TEMPLATE/good-first-issue.md",
        "docs/ARCHITECTURE.md",
        "docs/good-first-issues.md",
        "docs/adr/ADR-001-crossplane-vs-terraform.md",
        "docs/adr/ADR-002-focus-cost-schema.md",
        "docs/adr/ADR-003-plan-hash-approval.md",
        "docs/runbooks/onboarding-team.md",
        "docs/runbooks/rotating-keys.md",
        "docs/runbooks/handling-drift.md",
    ]
    for rel_path in expected_files:
        path = REPO_ROOT / rel_path
        assert path.is_file(), f"Missing required M1 file: {rel_path}"
        assert path.read_text(encoding="utf-8").strip(), f"Empty file: {rel_path}"

    license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text
    assert "Version 2.0" in license_text

    issues_text = (REPO_ROOT / "docs/good-first-issues.md").read_text(encoding="utf-8")
    numbered_items = re.findall(r"(?m)^\d+\.\s+\*\*", issues_text)
    assert len(numbered_items) == 10, f"Expected 10 good first issues, found {len(numbered_items)}"


def test_no_prohibited_attribution_strings() -> None:
    forbidden = (
        "co-" + "authored-by",
        "generated " + "with",
        "generated " + "by",
    )
    for path in REPO_ROOT.rglob("*"):
        if ".venv" in path.parts or ".git" in path.parts or not path.is_file():
            continue
        if path.suffix not in {".md", ".py", ".yaml", ".yml", ".rego", ".json", ".txt", ".toml"}:
            continue
        text = path.read_text(encoding="utf-8").lower()
        for phrase in forbidden:
            assert phrase not in text, f"Forbidden phrase {phrase!r} found in {path}"


def test_opa_rego_structure_and_fixtures() -> None:
    rego_path = REPO_ROOT / "policy/opa/terraform_guardrails.rego"
    test_rego_path = REPO_ROOT / "policy/opa/terraform_guardrails_test.rego"
    assert rego_path.is_file()
    assert test_rego_path.is_file()

    rego_text = rego_path.read_text(encoding="utf-8")
    assert "import rego.v1" in rego_text
    for tag in ("owner", "cost_center", "env", "app"):
        assert f'"{tag}"' in rego_text
    for rule_check in (
        "allowed_regions",
        "storage_encrypted",
        "public_access_prevention",
        "allUsers",
    ):
        assert rule_check in rego_text

    compliant = json.loads((REPO_ROOT / "policy/opa/fixtures/compliant_plan.json").read_text())
    non_compliant = json.loads(
        (REPO_ROOT / "policy/opa/fixtures/non_compliant_plan.json").read_text()
    )
    assert len(compliant["resource_changes"]) >= 3
    assert len(non_compliant["resource_changes"]) >= 3
    assert non_compliant["variables"]["region"]["value"] == "us-west-9"
    assert non_compliant["resource_changes"][0]["change"]["after"]["block_public_acls"] is False
    assert non_compliant["resource_changes"][1]["change"]["after"]["storage_encrypted"] is False
    assert non_compliant["resource_changes"][2]["change"]["after"]["encryption"] == []


def test_kyverno_policies_and_test_suite_valid_yaml() -> None:
    kyverno_dir = REPO_ROOT / "policy/kyverno"
    policy_files = [
        kyverno_dir / "require-labels.yaml",
        kyverno_dir / "disallow-privileged.yaml",
        kyverno_dir / "require-encrypted-storage.yaml",
    ]
    loaded_policy_names: set[str] = set()
    for policy_file in policy_files:
        doc = yaml.safe_load(policy_file.read_text(encoding="utf-8"))
        assert doc["apiVersion"] == "kyverno.io/v1"
        assert doc["kind"] == "ClusterPolicy"
        assert doc["spec"]["validationFailureAction"] == "Enforce"
        assert len(doc["spec"]["rules"]) >= 1
        loaded_policy_names.add(doc["metadata"]["name"])

    test_manifest = yaml.safe_load((kyverno_dir / "tests/kyverno-test.yaml").read_text())
    assert test_manifest["kind"] == "Test"
    tested_policies = {entry["policy"] for entry in test_manifest["results"]}
    assert loaded_policy_names.issubset(tested_policies)

    resources = list(yaml.safe_load_all((kyverno_dir / "tests/resources.yaml").read_text()))
    names = {res["metadata"]["name"] for res in resources if res}
    expected_names = {
        "compliant-pod",
        "unlabelled-privileged-pod",
        "compliant-pvc",
        "unencrypted-pvc",
    }
    assert expected_names <= names
