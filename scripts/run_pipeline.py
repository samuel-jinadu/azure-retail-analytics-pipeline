import base64
import json
import os
import time
from pathlib import Path
from string import Template

import requests
import urllib3
import yaml
from azure.core.credentials import AccessToken
from azure.storage.blob import BlobServiceClient
from fabric_resources import (
    BASE_URL,
    WORKSPACE_NAME,
    get_headers,
    get_or_create_item,
    get_or_create_workspace,
)

urllib3.disable_warnings()
headers = get_headers()

SCRIPT_DIR = Path(__file__).resolve().parent
PIPELINE_YAML_PATH = SCRIPT_DIR / "config" / "pipeline.yaml"

workspace_id = get_or_create_workspace(WORKSPACE_NAME)
lakehouse_id = get_or_create_item(workspace_id, "RetailLakehouse", "Lakehouse")
warehouse_id = get_or_create_item(workspace_id, "RetailWarehouse", "Warehouse")
ingest_pipeline_id = get_or_create_item(workspace_id, "Ingest Bronze Pipeline", "DataPipeline")
transform_pipeline_id = get_or_create_item(workspace_id, "Sales Pipeline", "DataPipeline")

lh_info = requests.get(
    f"{BASE_URL}/workspaces/{workspace_id}/lakehouses/{lakehouse_id}",
    headers=headers,
    verify=False,
).json()
sql_endpoint_id = lh_info["properties"]["sqlEndpointProperties"]["id"]

cfg = yaml.safe_load(
    Template(PIPELINE_YAML_PATH.read_text(encoding="utf-8")).substitute(
        WORKSPACE_ID=workspace_id,
        LAKEHOUSE_ID=lakehouse_id,
        WAREHOUSE_ID=warehouse_id,
    )
)


def update_pipeline(pid: str, payload_obj: dict) -> None:
    encoded = base64.b64encode(json.dumps(payload_obj, indent=2).encode("utf-8")).decode("utf-8")
    resp = requests.post(
        f"{BASE_URL}/workspaces/{workspace_id}/items/{pid}/updateDefinition",
        headers=headers,
        json={
            "definition": {
                "parts": [
                    {
                        "path": "pipeline-content.json",
                        "payload": encoded,
                        "payloadType": "InlineBase64",
                    }
                ]
            }
        },
        verify=False,
    )
    resp.raise_for_status()


def run_and_wait(pid: str, label: str, body: dict | None = None) -> None:
    resp = requests.post(
        f"{BASE_URL}/workspaces/{workspace_id}/items/{pid}/jobs/instances?jobType=Pipeline",
        headers=headers,
        json=body or {},
        verify=False,
    )
    resp.raise_for_status()
    job_id = (
        resp.json().get("id")
        if resp.text
        else resp.headers.get("Location", "").rstrip("/").split("/")[-1]
    )
    status = "Running"
    while status in ("Running", "NotStarted", "InProgress"):
        time.sleep(2)
        poll = requests.get(
            f"{BASE_URL}/workspaces/{workspace_id}/items/{pid}/jobs/instances/{job_id}",
            headers=headers,
            verify=False,
        ).json()
        status = poll.get("status")
        print(f"[{label}] status: {status}")
    if status != "Completed":
        raise RuntimeError(f"[{label}] failed: {poll}")


update_pipeline(
    ingest_pipeline_id,
    {"properties": {"parameters": cfg["parameters"], "activities": cfg["ingest_activities"]}},
)
update_pipeline(
    transform_pipeline_id,
    {"properties": {"activities": cfg["transform_activities"]}},
)


class StaticTokenCredential:
    def __init__(self, token: str):
        self._token = token

    def get_token(self, *scopes, **kwargs) -> AccessToken:
        return AccessToken(self._token, int(time.time()) + 3600)


blob_service = BlobServiceClient(
    account_url=f"{os.getenv('FABRIC_HOST')}/onelake",
    credential=StaticTokenCredential(os.getenv("STORAGE_TOKEN")),
    connection_verify=False,
)
container = blob_service.get_container_client(WORKSPACE_NAME)
csv_files = sorted(
    b.name.split("/")[-1]
    for b in container.list_blobs(name_starts_with="RetailLakehouse.Lakehouse/Files/")
    if b.name.endswith(".csv") and b.size > 0
)

for csv_file in csv_files:
    print(f"Processing {csv_file}...")
    run_and_wait(
        ingest_pipeline_id,
        f"Ingest {csv_file}",
        {"executionData": {"parameters": {"fileName": csv_file}}},
    )
    refresh_resp = requests.post(
        f"{BASE_URL}/workspaces/{workspace_id}/sqlEndpoints/{sql_endpoint_id}/refreshMetadata",
        headers=headers,
        json={},
        verify=False,
    )
    refresh_resp.raise_for_status()
    run_and_wait(transform_pipeline_id, f"Transform {csv_file}")
    print(f"Completed {csv_file}!")
