"""OIDC JWT verification using JWKS for human users and agent service accounts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWK, PyJWKClient

from services.shared.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified identity extracted from an OIDC bearer token."""

    sub: str
    roles: frozenset[str]
    scopes: frozenset[str]
    principal_kind: str


class OIDCVerifier:
    """Verifies RS256 OIDC JWTs against inline JWKS JSON or a remote JWKS URL."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._jwk_client: PyJWKClient | None = (
            PyJWKClient(settings.oidc_jwks_url) if settings.oidc_jwks_url else None
        )

    def _resolve_signing_key(self, token: str) -> Any:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")

        if self.settings.oidc_jwks_json:
            jwks_data = json.loads(self.settings.oidc_jwks_json)
            keys = jwks_data.get("keys", [])
            if not keys:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Empty JWKS key set configured",
                )
            selected = next((k for k in keys if k.get("kid") == kid), None) if kid else keys[0]
            if selected is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Unknown signing key kid",
                )
            return PyJWK.from_dict(selected).key

        if self._jwk_client is not None:
            return self._jwk_client.get_signing_key_from_jwt(token).key

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OIDC JWKS source is not configured",
        )

    def verify(self, token: str) -> AuthenticatedPrincipal:
        """Validate JWT signature, issuer, audience, and expiry."""
        try:
            key = self._resolve_signing_key(token)
            claims = jwt.decode(
                token,
                key=key,
                algorithms=["RS256"],
                audience=self.settings.oidc_audience,
                issuer=self.settings.oidc_issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except HTTPException:
            raise
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid OIDC token: {exc}",
            ) from exc

        raw_roles = claims.get("roles", [])
        roles = frozenset(str(r) for r in raw_roles) if isinstance(raw_roles, list) else frozenset()
        raw_scope = str(claims.get("scope", ""))
        scopes = frozenset(part for part in raw_scope.split() if part)
        principal_kind = "service_account" if claims.get("client_id") else "user"
        return AuthenticatedPrincipal(
            sub=str(claims["sub"]),
            roles=roles,
            scopes=scopes,
            principal_kind=principal_kind,
        )


def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),  # noqa: B008
) -> AuthenticatedPrincipal:
    """FastAPI dependency enforcing bearer OIDC authentication."""
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    if not settings.auth_required:
        return AuthenticatedPrincipal(
            sub="local-demo",
            roles=frozenset({"admin"}),
            scopes=frozenset({"platform:read", "platform:write", "agent:query"}),
            principal_kind="service_account",
        )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    verifier: OIDCVerifier = getattr(request.app.state, "oidc_verifier", OIDCVerifier(settings))
    return verifier.verify(credentials.credentials)


def require_scope(required_scope: str) -> Any:
    """FastAPI dependency enforcing an OIDC scope."""

    def _checker(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),  # noqa: B008
    ) -> AuthenticatedPrincipal:
        if required_scope not in principal.scopes and "admin" not in principal.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required scope {required_scope!r}",
            )
        return principal

    return _checker
