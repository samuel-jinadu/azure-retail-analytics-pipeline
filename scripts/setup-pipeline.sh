#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

source ./mint-tokens.sh
uv run ./fabric_resources.py || echo "Something went wrong with creating the resources"
uv run ./create_table.py || echo "Something went wrong with creating the table"
uv run ./upload_data.py || echo "Something went wrong with uploading the data"