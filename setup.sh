#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 1. Python packages
uv sync

# 2. Fabric emulator
EMULATOR_DIR="${HOME}/fabric-emulator"
if [ ! -d "$EMULATOR_DIR" ]; then
  git clone https://github.com "$EMULATOR_DIR"
fi

cd "$EMULATOR_DIR"
make doctor
make up PROFILE="--profile governance --profile airflow"
make status

# 3. Provision simulated legacy store container
cd "${PROJECT_DIR}/terraform"
terraform init
terraform apply -auto-approve
