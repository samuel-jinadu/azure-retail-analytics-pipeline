#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# 1. Python packages
uv sync

# 2. Fabric emulator
EMULATOR_DIR="fabric-emulator"
if [ ! -d "$EMULATOR_DIR" ]; then
  git clone https://github.com/calvinchengx/fabric-emulator
fi

cd "$EMULATOR_DIR"
make doctor
make up PROFILE="--profile governance --profile airflow"
make status

# 3. Provision simulated legacy store container
cd "${PROJECT_DIR}/terraform"
terraform init
terraform apply -auto-approve

docker exec legacy-store-vm /usr/local/bin/upload_sales.sh