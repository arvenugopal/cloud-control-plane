"""Unit tests for Milestone 6 offline demo runner, Docker Compose, kind, and README."""

from __future__ import annotations

from pathlib import Path

import yaml

from demo.seed_and_run import run_offline_demo

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_offline_demo_runner_produces_all_outputs(tmp_path: Path) -> None:
    summary = run_offline_demo(output_dir=tmp_path)
    assert summary["synced_resources"] == 3
    assert summary["costs"]["line_item_count"] == 7
    assert summary["costs"]["total_effective_usd"] == 1725.0
    assert summary["waste"]["waste_count"] == 2
    assert summary["drift"]["status"] == "drifted"
    assert summary["compliance_percent"] == 50.0
    assert summary["mcp_inventory_count"] == 2

    assert (tmp_path / "compliance_report.json").is_file()
    html_report = (tmp_path / "compliance_report.html").read_text(encoding="utf-8")
    assert "Multi-Cloud Policy Compliance Report" in html_report


def test_demo_compose_kind_ci_and_readme_sections() -> None:
    compose = yaml.safe_load((REPO_ROOT / "demo/docker-compose.yml").read_text(encoding="utf-8"))
    expected_services = {
        "postgres",
        "localstack",
        "azurite",
        "gcp-storage-emulator",
        "inventory",
        "finops",
    }
    assert expected_services <= set(compose["services"].keys())

    kind_cfg = yaml.safe_load((REPO_ROOT / "demo/kind-config.yaml").read_text(encoding="utf-8"))
    assert kind_cfg["kind"] == "Cluster"
    assert len(kind_cfg["nodes"]) == 2

    ci_cfg = yaml.safe_load(
        (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    )
    assert {"python-and-demo", "opa-and-kyverno", "terraform-validate-tflint-checkov"} <= set(
        ci_cfg["jobs"].keys()
    )

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for heading in (
        "## Product Statement",
        "## Description & Objective",
        "## Quick Start",
        "## Architecture Summary",
        "## Demo Procedures",
    ):
        assert heading in readme, f"Missing section {heading} in README.md"
