"""Unit tests for Milestone 3 Crossplane XRDs, Compositions, Providers, and Claims."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CROSSPLANE_DIR = REPO_ROOT / "crossplane"


def _load_yaml_docs(path: Path) -> list[dict[str, Any]]:
    return [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if doc]


def test_providers_and_workload_identity_configs() -> None:
    docs = _load_yaml_docs(CROSSPLANE_DIR / "providers/providers.yaml")
    providers = [d for d in docs if d["kind"] == "Provider"]
    configs = {d["apiVersion"]: d for d in docs if d["kind"] == "ProviderConfig"}

    assert len(providers) == 9
    assert configs["aws.upbound.io/v1beta1"]["spec"]["credentials"]["source"] == "IRSA"
    assert configs["azure.upbound.io/v1beta1"]["spec"]["credentials"]["source"] == "OIDCTokenFile"
    assert configs["gcp.upbound.io/v1beta1"]["spec"]["credentials"]["source"] == "InjectedIdentity"


def test_xrds_define_required_parameters_and_claims() -> None:
    expected = {
        "xdatabase.yaml": ("XDatabase", "Database"),
        "xbucket.yaml": ("XBucket", "Bucket"),
        "xcluster.yaml": ("XCluster", "Cluster"),
    }
    for fname, (xrd_kind, claim_kind) in expected.items():
        docs = _load_yaml_docs(CROSSPLANE_DIR / "xrds" / fname)
        assert len(docs) == 1
        xrd = docs[0]
        assert xrd["apiVersion"] == "apiextensions.crossplane.io/v1"
        assert xrd["kind"] == "CompositeResourceDefinition"
        assert xrd["spec"]["names"]["kind"] == xrd_kind
        assert xrd["spec"]["claimNames"]["kind"] == claim_kind

        params_schema = xrd["spec"]["versions"][0]["schema"]["openAPIV3Schema"]["properties"][
            "spec"
        ]["properties"]["parameters"]
        required = set(params_schema["required"])
        assert {"cloud", "region", "owner", "costCenter", "env", "app"} <= required


def test_compositions_cover_all_clouds_and_enforce_security() -> None:
    comp_files = {
        "XDatabase": CROSSPLANE_DIR / "compositions/xdatabase.yaml",
        "XBucket": CROSSPLANE_DIR / "compositions/xbucket.yaml",
        "XCluster": CROSSPLANE_DIR / "compositions/xcluster.yaml",
    }
    for xrd_kind, comp_path in comp_files.items():
        docs = _load_yaml_docs(comp_path)
        assert len(docs) == 3
        clouds = {d["metadata"]["labels"]["cloud"] for d in docs}
        assert clouds == {"aws", "azure", "gcp"}
        for comp in docs:
            assert comp["spec"]["compositeTypeRef"]["kind"] == xrd_kind
            assert len(comp["spec"]["patchSets"]) == 1

    bucket_text = comp_files["XBucket"].read_text(encoding="utf-8")
    assert "blockPublicAcls: true" in bucket_text
    assert "allowNestedItemsToBePublic: false" in bucket_text
    assert "publicAccessPrevention: enforced" in bucket_text


def test_sample_claims_match_xrd_contract() -> None:
    claims = _load_yaml_docs(CROSSPLANE_DIR / "examples/claims.yaml")
    assert {c["kind"] for c in claims} == {"Database", "Bucket", "Cluster"}
    for claim in claims:
        params = claim["spec"]["parameters"]
        assert params["cloud"] in {"aws", "azure", "gcp"}
        assert params["env"] in {"dev", "stage", "prod"}
        assert re.match(r"^cc-[0-9]{4}$", params["costCenter"])
        assert claim["spec"]["compositionSelector"]["matchLabels"]["cloud"] == params["cloud"]
