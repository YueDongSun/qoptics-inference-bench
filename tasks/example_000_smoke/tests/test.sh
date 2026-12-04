#!/bin/bash
# Harbor verifier entrypoint. Pytest is installed in tests/Dockerfile.
# This script does not install packages and does not download files.
# Defaults are the Harbor paths. The local harness may set
# QOINFER_VERIFIER_LOG_DIR and QOINFER_TESTS_DIR.
# See docs/adr/0004-harbor-task-package.md.

set -u

log_dir="${QOINFER_VERIFIER_LOG_DIR:-/logs/verifier}"
tests_dir="${QOINFER_TESTS_DIR:-/tests}"
mkdir -p "${log_dir}"

if pytest "${tests_dir}/test_outputs.py" -rA; then
  echo 1 > "${log_dir}/reward.txt"
else
  echo 0 > "${log_dir}/reward.txt"
fi
