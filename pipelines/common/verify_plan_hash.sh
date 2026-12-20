#!/usr/bin/env sh
set -eu

if [ $# -lt 2 ]; then
  echo "Usage: $0 <plan-binary> <expected-sha256-file-or-digest>" >&2
  exit 2
fi

PLAN_FILE="$1"
EXPECTED_INPUT="$2"

if [ ! -f "${PLAN_FILE}" ]; then
  echo "ERROR: Terraform plan binary not found at ${PLAN_FILE}" >&2
  exit 1
fi

if [ -f "${EXPECTED_INPUT}" ]; then
  EXPECTED_HASH="$(awk '{print $1}' "${EXPECTED_INPUT}" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')"
else
  EXPECTED_HASH="$(printf '%s' "${EXPECTED_INPUT}" | awk '{print $1}' | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')"
fi

if ! printf '%s' "${EXPECTED_HASH}" | grep -Eq '^[a-f0-9]{64}$'; then
  echo "ERROR: Invalid expected SHA-256 digest: '${EXPECTED_HASH}'" >&2
  exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
  ACTUAL_HASH="$(sha256sum "${PLAN_FILE}" | awk '{print $1}' | tr '[:upper:]' '[:lower:]')"
elif command -v shasum >/dev/null 2>&1; then
  ACTUAL_HASH="$(shasum -a 256 "${PLAN_FILE}" | awk '{print $1}' | tr '[:upper:]' '[:lower:]')"
else
  echo "ERROR: Neither sha256sum nor shasum is installed." >&2
  exit 1
fi

if [ "${ACTUAL_HASH}" != "${EXPECTED_HASH}" ]; then
  echo "SECURITY ABORT: Plan hash mismatch!" >&2
  echo "  Approved SHA-256 : ${EXPECTED_HASH}" >&2
  echo "  Actual SHA-256   : ${ACTUAL_HASH}" >&2
  exit 1
fi

echo "Approved plan SHA-256 verified (${ACTUAL_HASH}). Safe to apply ${PLAN_FILE}."
