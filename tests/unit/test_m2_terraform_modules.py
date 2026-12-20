"""Unit tests for Milestone 2 multi-cloud Terraform modules and environments."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CLOUDS = ("aws", "azure", "gcp")
ENVS = ("dev", "stage", "prod")


def _extract_tf_vars(tfvars_path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in tfvars_path.read_text(encoding="utf-8").splitlines():
        match = re.match(r'^([a-z_]+)\s*=\s*"([^"]*)"$', line.strip())
        if match:
            parsed[match.group(1)] = match.group(2)
    return parsed


def test_modules_and_tflint_config_exist() -> None:
    assert (REPO_ROOT / ".tflint.hcl").is_file()
    for mod in ("common", *CLOUDS):
        mod_dir = REPO_ROOT / "modules" / mod
        assert (mod_dir / "versions.tf").is_file()
        assert (mod_dir / "variables.tf").is_file()
        assert (mod_dir / "outputs.tf").is_file()
        tftest_files = list((mod_dir / "tests").glob("*.tftest.hcl"))
        assert len(tftest_files) >= 1, f"Missing .tftest.hcl in {mod}"

    assert (REPO_ROOT / "tests/terraform/contract_parity.tftest.hcl").is_file()


def test_environments_have_non_overlapping_cidrs_and_contract_vars() -> None:
    allowed_regions = {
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
    networks: list[tuple[str, ipaddress.IPv4Network]] = []

    for cloud in CLOUDS:
        for env in ENVS:
            env_dir = REPO_ROOT / "envs" / cloud / env
            for fname in (
                "versions.tf",
                "variables.tf",
                "main.tf",
                "outputs.tf",
                "terraform.tfvars",
            ):
                assert (env_dir / fname).is_file(), f"Missing {cloud}/{env}/{fname}"

            vals = _extract_tf_vars(env_dir / "terraform.tfvars")
            assert vals["env"] == env
            assert vals["region"] in allowed_regions
            assert vals["owner"] == "platform-core"
            assert re.match(r"^cc-[0-9]{4}$", vals["cost_center"])
            assert vals["cluster_size"] in {"small", "medium", "large"}

            net = ipaddress.IPv4Network(vals["cidr"], strict=True)
            for other_label, other_net in networks:
                assert not net.overlaps(other_net), (
                    f"{cloud}/{env} CIDR {net} overlaps with {other_label} ({other_net})"
                )
            networks.append((f"{cloud}/{env}", net))


def test_terraform_security_controls_and_hcl_brace_balance() -> None:
    aws_text = "".join(
        p.read_text(encoding="utf-8") for p in (REPO_ROOT / "modules/aws").glob("*.tf")
    )
    assert "enable_key_rotation     = true" in aws_text
    assert "block_public_acls       = true" in aws_text
    assert "endpoint_public_access  = false" in aws_text
    assert "storage_encrypted                   = true" in aws_text

    azure_text = "".join(
        p.read_text(encoding="utf-8") for p in (REPO_ROOT / "modules/azure").glob("*.tf")
    )
    assert "private_cluster_enabled           = true" in azure_text
    assert re.search(r'min_tls_version\s+=\s+"TLS1_2"', azure_text)
    assert re.search(r"allow_nested_items_to_be_public\s+=\s+false", azure_text)
    assert "public_network_access_enabled = false" in azure_text

    gcp_text = "".join(
        p.read_text(encoding="utf-8") for p in (REPO_ROOT / "modules/gcp").glob("*.tf")
    )
    assert "enable_private_endpoint = true" in gcp_text
    assert 'public_access_prevention    = "enforced"' in gcp_text
    assert "ipv4_enabled    = false" in gcp_text

    for tf_path in REPO_ROOT.rglob("*.tf*"):
        if ".venv" in tf_path.parts or not tf_path.is_file():
            continue
        if tf_path.suffix not in {".tf", ".hcl", ".tfvars"}:
            continue
        content = tf_path.read_text(encoding="utf-8")
        assert content.count("{") == content.count("}"), f"Unbalanced braces in {tf_path}"


def test_no_unused_or_undeclared_terraform_variables() -> None:
    tf_dirs = [REPO_ROOT / "modules" / m for m in ("common", *CLOUDS)] + [
        REPO_ROOT / "envs" / c / e for c in CLOUDS for e in ENVS
    ]
    for tf_dir in tf_dirs:
        body = "".join(p.read_text(encoding="utf-8") for p in tf_dir.glob("*.tf"))
        non_vars = "".join(
            p.read_text(encoding="utf-8") for p in tf_dir.glob("*.tf") if p.name != "variables.tf"
        )
        declared = set(re.findall(r'(?m)^variable\s+"([a-z0-9_]+)"', body))
        referenced = set(re.findall(r"\bvar\.([a-z0-9_]+)", non_vars))
        missing = referenced - declared
        unused = declared - referenced
        assert not missing, f"{tf_dir}: undeclared var references {missing}"
        assert not unused, f"{tf_dir}: unused variable declarations {unused}"
