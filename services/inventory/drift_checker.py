"""Scheduled and on-demand Terraform configuration drift evaluator."""

from __future__ import annotations

import json
import shutil
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.shared.models import CloudResource, DriftCheckRecord


def extract_drifted_addresses(plan_json: dict[str, Any]) -> list[str]:
    """Return resource addresses whose Terraform plan actions are non-noop."""
    drifted: list[str] = []
    for rc in plan_json.get("resource_changes", []):
        actions = set(rc.get("change", {}).get("actions", []))
        if actions and actions != {"no-op"}:
            drifted.append(str(rc.get("address", rc.get("type", "unknown"))))
    return drifted


def record_drift_check(
    db: Session,
    *,
    cloud: str,
    env: str,
    plan_exit_code: int,
    plan_json: dict[str, Any],
) -> DriftCheckRecord:
    """Persist drift status and flag matching inventory resources."""
    drifted = extract_drifted_addresses(plan_json)
    if plan_exit_code == 0 and not drifted:
        status = "in_sync"
        summary = f"{cloud}/{env}: no configuration drift detected."
    elif plan_exit_code == 1:
        status = "error"
        summary = f"{cloud}/{env}: terraform plan failed with exit code 1."
    else:
        status = "drifted"
        summary = f"{cloud}/{env}: {len(drifted)} drifted resource(s): {', '.join(drifted[:5])}"

    record = DriftCheckRecord(
        cloud=cloud,
        env=env,
        status=status,
        plan_exit_code=plan_exit_code,
        drifted_resources_json=drifted,
        summary=summary,
    )
    db.add(record)

    existing = db.scalars(
        select(CloudResource).where(CloudResource.cloud == cloud, CloudResource.env == env)
    ).all()
    for res in existing:
        if any(addr.endswith(res.name) or res.resource_id in addr for addr in drifted):
            res.drift_status = "drifted"
        elif status == "in_sync":
            res.drift_status = "in_sync"

    db.commit()
    db.refresh(record)
    return record


def run_terraform_plan_drift_check(env_dir: Path) -> tuple[int, dict[str, Any]]:
    """Run local terraform plan in detailed-exitcode mode when CLI is installed."""
    tf_bin = shutil.which("terraform")
    if tf_bin is None:
        return 0, {"resource_changes": []}

    plan_path = env_dir / "drift.tfplan"
    plan_proc = subprocess.run(  # nosec B603
        [tf_bin, "plan", "-detailed-exitcode", "-no-color", f"-out={plan_path}"],
        cwd=str(env_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if plan_proc.returncode == 1 or not plan_path.is_file():
        return int(plan_proc.returncode), {"resource_changes": []}

    show_proc = subprocess.run(  # nosec B603
        [tf_bin, "show", "-json", str(plan_path)],
        cwd=str(env_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    plan_path.unlink(missing_ok=True)
    data = json.loads(show_proc.stdout) if show_proc.returncode == 0 else {"resource_changes": []}
    return int(plan_proc.returncode), data
