#!/usr/bin/env bash
set -e

# Find where pre-commit installed stylelint-config-standard:
# lib/node_modules on Linux/macOS, next to the stylelint binary on Windows.
BIN_DIR="$(dirname "$(command -v stylelint)")"
NODE_MODULES="$(dirname "$BIN_DIR")/lib/node_modules"
if [ ! -d "$NODE_MODULES" ]; then
  NODE_MODULES="$BIN_DIR/node_modules"
fi

exec stylelint \
  --config-basedir "$NODE_MODULES" \
  --fix \
  "$@"
