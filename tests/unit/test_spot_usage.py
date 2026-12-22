"""Spot changes the price of compute, not the type of charge."""

import json
from pathlib import Path

from services.finops.ingesters import ingest_from_source

FIXTURE = Path(__file__).resolve().parents[2] / "demo/sample_data/spot_usage.json"


def test_spot_compute_is_usage_across_clouds() -> None:
    batches = json.loads(FIXTURE.read_text(encoding="utf-8"))
    currencies = {"AWS": "USD", "AZURE": "EUR", "GCP": "GBP"}
    providers = []
    for batch in batches:
        (row,) = ingest_from_source(**batch)
        providers.append(row.provider_name)
        assert row.service_category == "Compute"
        assert row.charge_category == "Usage"
        assert row.pricing_category == "Spot"
        assert row.billing_currency == currencies[row.provider_name]

    assert sorted(providers) == sorted(currencies)
