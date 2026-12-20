#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "Running offline multi-cloud control-plane demo..."
if [ -x "${ROOT_DIR}/.venv/bin/python" ]; then
  "${ROOT_DIR}/.venv/bin/python" "${SCRIPT_DIR}/seed_and_run.py"
else
  python3 "${SCRIPT_DIR}/seed_and_run.py"
fi

echo "Compliance reports written to ${SCRIPT_DIR}/output/"
