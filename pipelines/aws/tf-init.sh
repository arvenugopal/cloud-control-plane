#!/usr/bin/env bash
# Initialises an envs/aws/<env> root against the S3 state bucket with DynamoDB locking.
# Usage: tf-init.sh <terraform-root>
set -euo pipefail

ROOT="${1:?terraform root required}"
: "${TF_STATE_BUCKET:?TF_STATE_BUCKET must be set on the CodeBuild project}"
: "${TF_LOCK_TABLE:?TF_LOCK_TABLE must be set on the CodeBuild project}"

terraform -chdir="${ROOT}" init -input=false \
  -backend-config="bucket=${TF_STATE_BUCKET}" \
  -backend-config="key=${ROOT}/terraform.tfstate" \
  -backend-config="region=${AWS_REGION}" \
  -backend-config="dynamodb_table=${TF_LOCK_TABLE}" \
  -backend-config="encrypt=true"
