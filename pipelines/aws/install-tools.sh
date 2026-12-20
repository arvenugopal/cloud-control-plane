#!/usr/bin/env bash
# Installs pinned CI tools on the CodeBuild standard image, which ships none of them.
# Usage: install-tools.sh terraform [tflint] [checkov] [conftest]
set -euo pipefail

TF_VERSION="${TF_VERSION:-1.9.8}"
TFLINT_VERSION="${TFLINT_VERSION:-v0.54.0}"
CONFTEST_VERSION="${CONFTEST_VERSION:-0.71.1}"
CHECKOV_VERSION="${CHECKOV_VERSION:-3.4.15}"
BIN_DIR="/usr/local/bin"
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

for tool in "$@"; do
  case "${tool}" in
    terraform)
      base="https://releases.hashicorp.com/terraform/${TF_VERSION}"
      zip="terraform_${TF_VERSION}_linux_amd64.zip"
      curl -fsSLo "${WORK}/${zip}" "${base}/${zip}"
      curl -fsSLo "${WORK}/SHA256SUMS" "${base}/terraform_${TF_VERSION}_SHA256SUMS"
      (cd "${WORK}" && grep " ${zip}\$" SHA256SUMS | sha256sum -c -)
      unzip -oq "${WORK}/${zip}" -d "${BIN_DIR}"
      ;;
    tflint)
      curl -fsSLo "${WORK}/tflint.zip" \
        "https://github.com/terraform-linters/tflint/releases/download/${TFLINT_VERSION}/tflint_linux_amd64.zip"
      unzip -oq "${WORK}/tflint.zip" -d "${BIN_DIR}"
      ;;
    checkov)
      python3 -m pip install --quiet "checkov==${CHECKOV_VERSION}"
      ;;
    conftest)
      curl -fsSL \
        "https://github.com/open-policy-agent/conftest/releases/download/v${CONFTEST_VERSION}/conftest_${CONFTEST_VERSION}_Linux_x86_64.tar.gz" \
        | tar -xz -C "${BIN_DIR}" conftest
      ;;
    *)
      echo "Unknown tool: ${tool}" >&2
      exit 2
      ;;
  esac
done
