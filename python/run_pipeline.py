import time
import base64
import json
import requests
from fabric_resources import BASE_URL, get_headers, get_or_create_workspace, get_or_create_item

headers = get_headers()

WORKSPACE_ID = get_or_create_workspace("RetailAnalytics")
LAKEHOUSE_ID = get_or_create_item(WORKSPACE_ID, "RetailLakehouse", "Lakehouse")
WAREHOUSE_ID = get_or_create_item(WORKSPACE_ID, "RetailWarehouse", "Warehouse")

# 1. Get or create the DataPipeline item
pipeline_id = get_or_create_item(WORKSPACE_ID, "CopySalesToSQL", "DataPipeline")
print(f"Pipeline ID: {pipeline_id}")

# 2. Attach/Update the pipeline definition (Fabric expects base64-encoded pipeline-content.json)
pipeline_content = {
    "properties": {
        "activities": [
            {
                "name": "CopyBlobToSQL",
                "type": "Copy",
                "typeProperties": {
                    "source": {
                        "type": "DelimitedTextSource",
                        "storeSettings": {
                            "type": "LakehouseReadSettings",
                            "recursive": True,
                        },
                        "formatSettings": {
                            "type": "DelimitedTextReadSettings",
                        },
                        "datasetSettings": {
                            "type": "DelimitedText",
                            "typeProperties": {
                                "location": {
                                    "type": "LakehouseLocation",
                                    "fileName": "sales.csv",
                                    "folderPath": "Files",
                                },
                                "columnDelimiter": ",",
                                "firstRowAsHeader": True,
                            },
                            "linkedService": {
                                "name": "RetailLakehouse",
                                "properties": {
                                    "type": "Lakehouse",
                                    "typeProperties": {
                                        "workspaceId": WORKSPACE_ID,
                                        "artifactId": LAKEHOUSE_ID,
                                    },
                                },
                            },
                        },
                    },
                    "sink": {
                        "type": "LakehouseTableSink",
                        "writeBehavior": "insert",
                        "datasetSettings": {
                            "type": "DataWarehouseTable",
                            "typeProperties": {
                                "schema": "dbo",
                                "table": "RawSales",
                            },
                            "linkedService": {
                                "name": "RetailWarehouse",
                                "properties": {
                                    "type": "DataWarehouse",
                                    "typeProperties": {
                                        "workspaceId": WORKSPACE_ID,
                                        "artifactId": WAREHOUSE_ID,
                                    },
                                },
                            },
                        },
                    },
                },
            }
        ]
    }
}


encoded_payload = base64.b64encode(json.dumps(pipeline_content).encode("utf-8")).decode("utf-8")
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
