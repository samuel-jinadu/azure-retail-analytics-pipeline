#!/usr/bin/env bash
set -euo pipefail

EMULATOR_DIR="${HOME}/fabric-emulator"

if [ ! -d "$EMULATOR_DIR" ]; then
  git clone https://github.com/calvinchengx/fabric-emulator "$EMULATOR_DIR"
fi

cd "$EMULATOR_DIR"
make doctor
make up PROFILE="--profile governance --profile airflow"
make status