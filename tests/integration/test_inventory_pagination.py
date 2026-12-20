"""Inventory pagination through the authenticated API and a real SQLite database."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def seeded_inventory(inventory_client: TestClient, token_factory: Any) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token_factory()}"}
    resources = []
    for index in range(5):
        matches = index % 2 == 0
        resources.append(
            {
                "cloud": "aws" if matches else "gcp",
                "account_id": "sample-account",
                "region": "sample-region",
                "resource_type": "sample_bucket",
                "resource_id": f"sample-resource-{index}",
                "name": f"sample-bucket-{index}",
                "owner": "sample-team" if matches else "other-team",
                "cost_center": "sample-cost-center" if matches else "other-cost-center",
                "env": "prod" if matches else "dev",
                "compliant": not matches,
                "drift_status": "drifted" if matches else "in_sync",
            }
        )
    response = inventory_client.post(
        "/api/v1/resources/sync", headers=headers, json={"resources": resources}
    )
    assert response.status_code == 200
    assert response.json()["synced"] == 5
    return headers


def test_inventory_pages_preserve_order_and_response_shape(
    inventory_client: TestClient, seeded_inventory: dict[str, str]
) -> None:
    expected = [f"sample-resource-{index}" for index in reversed(range(5))]
    complete = inventory_client.get("/api/v1/resources", headers=seeded_inventory)
    assert complete.status_code == 200
    assert [row["resource_id"] for row in complete.json()] == expected

    pages = []
    for offset in (0, 2, 4):
        response = inventory_client.get(
            "/api/v1/resources",
            headers=seeded_inventory,
            params={"limit": 2, "offset": offset},
        )
        assert response.status_code == 200
        assert len(response.json()) == min(2, 5 - offset)
        pages.extend(response.json())
    assert pages == complete.json()


@pytest.mark.parametrize(
    "filters",
    [
        {"cloud": "aws"},
        {"owner": "sample-team"},
        {"cost_center": "sample-cost-center"},
        {"env": "prod"},
        {"compliant": "false"},
        {"drift_status": "drifted"},
        {"cloud": "aws", "env": "prod", "compliant": "false"},
    ],
)
def test_inventory_filters_are_applied_before_pagination(
    inventory_client: TestClient,
    seeded_inventory: dict[str, str],
    filters: dict[str, str],
) -> None:
    response = inventory_client.get(
        "/api/v1/resources",
        headers=seeded_inventory,
        params={**filters, "limit": 1, "offset": 1},
    )
    assert response.status_code == 200
    assert [row["resource_id"] for row in response.json()] == ["sample-resource-2"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"limit": 1}, [4]),
        ({"limit": 1000}, [4, 3, 2, 1, 0]),
        ({"offset": 3}, [1, 0]),
        ({"limit": 2, "offset": 5}, []),
        ({"limit": 2, "offset": 2**63 - 1}, []),
        ({"limit": 2, "owner": "missing-team"}, []),
    ],
)
def test_inventory_pagination_boundaries(
    inventory_client: TestClient,
    seeded_inventory: dict[str, str],
    params: dict[str, str | int],
    expected: list[int],
) -> None:
    response = inventory_client.get("/api/v1/resources", headers=seeded_inventory, params=params)
    assert response.status_code == 200
    assert [row["resource_id"] for row in response.json()] == [
        f"sample-resource-{index}" for index in expected
    ]


@pytest.mark.parametrize(
    ("parameter", "value"),
    [
        ("limit", "0"),
        ("limit", "-1"),
        ("limit", "1001"),
        ("limit", "1.5"),
        ("limit", "abc"),
        ("offset", "-1"),
        ("offset", "1.5"),
        ("offset", "abc"),
        ("offset", str(2**63)),
    ],
)
def test_inventory_rejects_invalid_pagination(
    inventory_client: TestClient, token_factory: Any, parameter: str, value: str
) -> None:
    response = inventory_client.get(
        "/api/v1/resources",
        headers={"Authorization": f"Bearer {token_factory(scope='platform:read')}"},
        params={parameter: value},
    )
    assert response.status_code == 422
    assert any(error["loc"] == ["query", parameter] for error in response.json()["detail"])


def test_inventory_pagination_preserves_read_scope(
    inventory_client: TestClient, token_factory: Any
) -> None:
    params = {"limit": 1, "offset": 0}
    assert inventory_client.get("/api/v1/resources", params=params).status_code == 401
    write_only = inventory_client.get(
        "/api/v1/resources",
        headers={"Authorization": f"Bearer {token_factory(scope='platform:write')}"},
        params=params,
    )
    assert write_only.status_code == 403
    read_only = inventory_client.get(
        "/api/v1/resources",
        headers={"Authorization": f"Bearer {token_factory(scope='platform:read')}"},
        params=params,
    )
    assert read_only.status_code == 200
    assert read_only.json() == []
