#!/usr/bin/env bash
set -e

NODE_MODULES="$(dirname "$(dirname "$(command -v stylelint)")")/lib/node_modules"

exec stylelint \
  --config-basedir "$NODE_MODULES" \
  --fix \
  "$@"
