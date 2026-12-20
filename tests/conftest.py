"""Shared test fixtures providing ephemeral RS256 JWKS auth and isolated DB state."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from services.finops.app import create_app as create_finops_app
from services.inventory.app import create_app as create_inventory_app
from services.shared.config import Settings


@pytest.fixture(scope="session")
def oidc_keypair() -> dict[str, Any]:
    """Generate an ephemeral RS256 keypair and JWKS payload for offline JWT verification."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk_dict = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
    jwk_dict["kid"] = "ccp-test-key-1"
    jwk_dict["alg"] = "RS256"
    jwk_dict["use"] = "sig"
    return {
        "private_key": private_key,
        "jwks_json": json.dumps({"keys": [jwk_dict]}),
        "kid": "ccp-test-key-1",
    }


@pytest.fixture()
def token_factory(oidc_keypair: dict[str, Any]):
    """Return a helper function minting signed RS256 JWT tokens."""

    def _mint(
        *,
        sub: str = "agent-finops-reader",
        roles: list[str] | None = None,
        scope: str = "platform:read platform:write agent:query",
        audience: str = "cloud-control-plane-api",
        issuer: str = "https://idp.controlplane.local",
        expires_in_seconds: int = 300,
        client_id: str | None = "agent-svc",
    ) -> str:
        now = int(time.time())
        payload: dict[str, Any] = {
            "sub": sub,
            "iss": issuer,
            "aud": audience,
            "iat": now,
            "exp": now + expires_in_seconds,
            "scope": scope,
            "roles": roles or ["platform-operator"],
        }
        if client_id is not None:
            payload["client_id"] = client_id
        return str(
            jwt.encode(
                payload,
                oidc_keypair["private_key"],
                algorithm="RS256",
                headers={"kid": oidc_keypair["kid"]},
            )
        )

    return _mint


@pytest.fixture()
def test_settings(tmp_path: Path, oidc_keypair: dict[str, Any]) -> Settings:
    """Isolated Settings sharing one temporary SQLite database and ephemeral JWKS."""
    db_path = tmp_path / "controlplane_test.db"
    return Settings(
        database_url=f"sqlite:///{db_path}",
        oidc_issuer="https://idp.controlplane.local",
        oidc_audience="cloud-control-plane-api",
        oidc_jwks_json=oidc_keypair["jwks_json"],
        auth_required=True,
        default_monthly_budget_usd=5000.0,
    )


@pytest.fixture()
def inventory_client(test_settings: Settings) -> Any:
    """FastAPI TestClient for the Inventory + MCP service."""
    app = create_inventory_app(test_settings)
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def finops_client(test_settings: Settings) -> Any:
    """FastAPI TestClient for the FinOps FOCUS service."""
    app = create_finops_app(test_settings)
    with TestClient(app) as client:
        yield client
