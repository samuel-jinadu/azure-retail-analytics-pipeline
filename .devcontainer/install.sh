#!/usr/bin/env bash
set -euo pipefail


# Python packages
uv sync

# Fabric emulator
EMULATOR_DIR="${HOME}/fabric-emulator"

if [ ! -d "$EMULATOR_DIR" ]; then
  git clone https://github.com/calvinchengx/fabric-emulator "$EMULATOR_DIR"
fi

cd "$EMULATOR_DIR"
make doctor
make up PROFILE="--profile governance --profile airflow"
make status


DEVCONTAINER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DEVCONTAINER_DIR"
cd ..
cd "terraform"
terraform init
terraform apply -auto-approve

docker exec legacy-store-vm /usr/local/bin/upload_sales.sh
