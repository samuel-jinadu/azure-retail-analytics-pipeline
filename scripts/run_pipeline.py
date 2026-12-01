import base64
import json
import time
from pathlib import Path
from string import Template

import requests
import urllib3
import yaml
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
pipeline_id = get_or_create_item(workspace_id, "Sales Pipeline", "DataPipeline")
print(f"Pipeline ID ({WORKSPACE_NAME}): {pipeline_id}")

pipeline_content = json.dumps(
    yaml.safe_load(
        Template(PIPELINE_YAML_PATH.read_text(encoding="utf-8")).substitute(
            WORKSPACE_ID=workspace_id,
            LAKEHOUSE_ID=lakehouse_id,
            WAREHOUSE_ID=warehouse_id,
        )
    ),
    indent=2,
)

encoded_payload = base64.b64encode(pipeline_content.encode("utf-8")).decode("utf-8")
def_resp = requests.post(
    f"{BASE_URL}/workspaces/{workspace_id}/items/{pipeline_id}/updateDefinition",
    headers=headers,
    json={
        "definition": {
            "parts": [
                {
                    "path": "pipeline-content.json",
                    "payload": encoded_payload,
                    "payloadType": "InlineBase64",
                }
            ]
        }
    },
    verify=False,
)
print("Update definition:", def_resp.status_code, def_resp.text)

print("Triggering Pipeline...")
resp = requests.post(
    f"{BASE_URL}/workspaces/{workspace_id}/items/{pipeline_id}/jobs/instances?jobType=Pipeline",
    headers=headers,
    verify=False,
)
if not resp.ok:
    print(f"Trigger failed ({resp.status_code}): {resp.text}")
    exit(1)

job_id = (
    resp.json().get("id")
    if resp.text
    else resp.headers.get("Location", "").rstrip("/").split("/")[-1]
)
print(f"Job ID: {job_id}")

status = "Running"
while status in ("Running", "NotStarted", "InProgress"):
    time.sleep(2)
    poll_resp = requests.get(
        f"{BASE_URL}/workspaces/{workspace_id}/items/{pipeline_id}/jobs/instances/{job_id}",
        headers=headers,
        verify=False,
    )
    status = poll_resp.json().get("status")
    print(f"Current status: {status}")

if status == "Completed":
    print("Pipeline executed successfully!")
else:
    print(f"Pipeline failed: {poll_resp.json()}")
