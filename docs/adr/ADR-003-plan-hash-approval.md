# ADR-003: SHA-256 Plan-Hash Approval Gate Across Native CI/CD Pipelines

- **Status:** Accepted
- **Date:** 2026-12-20
- **Decision Makers:** Security & Platform Engineering

## Context

In multi-stage infrastructure delivery pipelines, running `terraform plan` during pull-request checks and later running `terraform apply -auto-approve` in a separate apply stage introduces a Time-of-Check to Time-of-Use (TOCTOU) vulnerability:
- Out-of-band console changes, upstream module tag updates, or state mutations occurring between `Plan` and `Apply` can cause `terraform apply` to destroy or recreate resources the human approver never reviewed.
- Even when passing a saved `tfplan.bin` artifact between stages, compromised build buckets or intermediate jobs could tamper with the plan binary unless integrity is cryptographically bound to the human approval record.

## Decision

Every native pipeline (AWS CodePipeline V2, Azure Pipelines, GCP Cloud Build) implements the `plan-hash` verification pattern (`pipelines/common/verify_plan_hash.sh`):
1. The **Plan** stage writes the deterministic binary plan (`tfplan.bin`), its human-readable plan summary, and a cryptographic SHA-256 digest file (`tfplan.sha256`), storing them as immutable/versioned stage artifacts.
2. The **Approval** gate records the digest outside the artifact store, where the reviewer sees it: a CodePipeline variable (`PlanVars.PLAN_SHA256`) shown in the manual approval, an Azure Pipelines job output variable (`planStep.planSha256`) read by the deployment job behind the environment approval, and the `_APPROVED_PLAN_SHA256` substitution on the approved Cloud Build apply build. The `tfplan.sha256` file kept next to the plan is for people only and is never used for the check, because anyone able to replace the plan could replace that file too.
3. The **Apply** stage runs with an elevated least-privilege deployment role that downloads `tfplan.bin` and **aborts immediately** if `sha256sum tfplan.bin` does not match the approved hash before calling `terraform apply tfplan.bin`. Direct `terraform apply` without an approved plan hash is forbidden in CI.

## Consequences

- **Positive:** Bit-for-bit guarantee that the infrastructure mutations approved by platform/security leads are the exact mutations executed on AWS, Azure, and GCP.
- **Positive:** Identical security control across AWS S3 artifact passing, Azure Pipeline artifacts + Environment checks, and GCP GCS versioned objects + Cloud Build trigger approvals.
- **Trade-off:** Plans quickly become stale if concurrent merges alter the same environment state; pipelines must fail safely and require a clean re-plan when state serial mismatches occur.
