"""Configuration settings loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Inventory and FinOps services."""

    model_config = SettingsConfigDict(env_prefix="CCP_", extra="ignore")

    service_name: str = "cloud-control-plane"
    database_url: str = "sqlite:///./controlplane.db"
    oidc_issuer: str = "https://idp.controlplane.local"
    oidc_audience: str = "cloud-control-plane-api"
    oidc_jwks_url: str = ""
    oidc_jwks_json: str = ""
    auth_required: bool = True
    otel_endpoint: str = ""
    default_monthly_budget_usd: float = 10000.0
    report_output_dir: str = "./demo/output"


def get_settings() -> Settings:
    """Return a freshly loaded Settings instance."""
    return Settings()
