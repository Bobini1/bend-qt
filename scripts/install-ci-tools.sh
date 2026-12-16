#!/usr/bin/env bash
# Pinned Bend and Lean for ephemeral CI runners; no account credentials needed.
set -euo pipefail
bash "$(dirname "$0")/install-ci-bend.sh"
elan toolchain install leanprover/lean4:v4.34.0
if [[ -n "${GITHUB_PATH:-}" ]]; then
    echo "$HOME/.elan/bin" >> "$GITHUB_PATH"
fi
