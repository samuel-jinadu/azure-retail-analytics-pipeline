import base64
import json
import time
from pathlib import Path
from string import Template

import requests
import yaml
from fabric_resources import (
    BASE_URL,
    get_headers,
    get_or_create_item,
    get_or_create_workspace,
)


def yaml_to_json(yaml_path: str | Path, **variables: str) -> str:
    raw_yaml = Path(yaml_path).read_text(encoding="utf-8")
    rendered_yaml = Template(raw_yaml).substitute(**variables)
    data = yaml.safe_load(rendered_yaml)
    return json.dumps(data, indent=2)


headers = get_headers()

SCRIPT_DIR = Path(__file__).resolve().parent
PIPELINE_YAML_PATH = SCRIPT_DIR / "config" / "pipeline.yaml"
WORKSPACE_ID = get_or_create_workspace("RetailAnalytics")
LAKEHOUSE_ID = get_or_create_item(WORKSPACE_ID, "RetailLakehouse", "Lakehouse")
WAREHOUSE_ID = get_or_create_item(WORKSPACE_ID, "RetailWarehouse", "Warehouse")

pipeline_id = get_or_create_item(WORKSPACE_ID, "Sales Pipeline", "DataPipeline")
print(f"Pipeline ID: {pipeline_id}")

pipeline_content = yaml_to_json(
    PIPELINE_YAML_PATH,
    WORKSPACE_ID=WORKSPACE_ID,
    LAKEHOUSE_ID=LAKEHOUSE_ID,
    WAREHOUSE_ID=WAREHOUSE_ID,
)

encoded_payload = base64.b64encode(pipeline_content.encode("utf-8")).decode("utf-8")
def_resp = requests.post(
    f"{BASE_URL}/workspaces/{WORKSPACE_ID}/items/{pipeline_id}/updateDefinition",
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

# 3. Trigger the Pipeline (jobType MUST be in the query string!)
print("Triggering Pipeline...")
resp = requests.post(
    f"{BASE_URL}/workspaces/{WORKSPACE_ID}/items/{pipeline_id}/jobs/instances?jobType=Pipeline",
    headers=headers,
    verify=False,
)
if not resp.ok:
    print(f"Trigger failed ({resp.status_code}): {resp.text}")
    exit(1)

# Fabric returns 202 Accepted with empty body; job_id is at the end of the Location header (or in JSON if emulator returns it)
if resp.text:
    job_id = resp.json().get("id")
else:
    location = resp.headers.get("Location", "")
    job_id = location.rstrip("/").split("/")[-1]

print(f"Job ID: {job_id}")

# 4. Poll for completion
print("Waiting for pipeline to finish...")
status = "Running"
while status in ("Running", "NotStarted", "InProgress"):
    time.sleep(2)
    poll_resp = requests.get(
        f"{BASE_URL}/workspaces/{WORKSPACE_ID}/items/{pipeline_id}/jobs/instances/{job_id}",
        headers=headers,
        verify=False,
    )
    status = poll_resp.json().get("status")
    print(f"Current status: {status}")

if status == "Completed":
    print("Pipeline executed successfully!")
else:
    print(f"Pipeline failed: {poll_resp.json()}")
