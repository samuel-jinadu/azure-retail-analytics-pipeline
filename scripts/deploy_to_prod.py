import base64
import json
from pathlib import Path
from string import Template

import requests
import urllib3
import yaml
from fabric_resources import (
    BASE_URL,
    get_headers,
    get_or_create_item,
    get_or_create_workspace,
)

urllib3.disable_warnings()
headers = get_headers()

# 1. Idempotently get or create PROD workspace and items
prod_ws_id = get_or_create_workspace("RetailAnalytics_PROD")
lakehouse_id = get_or_create_item(prod_ws_id, "RetailLakehouse", "Lakehouse")
warehouse_id = get_or_create_item(prod_ws_id, "RetailWarehouse", "Warehouse")
ingest_pipeline_id = get_or_create_item(
    prod_ws_id, "Ingest Bronze Pipeline", "DataPipeline"
)
transform_pipeline_id = get_or_create_item(
    prod_ws_id, "Sales Pipeline", "DataPipeline"
)

# 2. Render the pipeline YAML for PROD
yaml_path = Path(__file__).resolve().parent / "config" / "pipeline.yaml"
rendered_yaml = Template(yaml_path.read_text(encoding="utf-8")).substitute(
    WORKSPACE_ID=prod_ws_id,
    LAKEHOUSE_ID=lakehouse_id,
    WAREHOUSE_ID=warehouse_id,
)
cfg = yaml.safe_load(rendered_yaml)


def deploy_pipeline(pipeline_id: str, payload_obj: dict, label: str) -> None:
    pipeline_json = json.dumps(payload_obj, indent=2)
    encoded = base64.b64encode(pipeline_json.encode("utf-8")).decode("utf-8")
    resp = requests.post(
        f"{BASE_URL}/workspaces/{prod_ws_id}/items/{pipeline_id}/updateDefinition",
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
    print(f"Production Deployment Status ({prod_ws_id} - {label}):", resp.status_code)


# 3. Deploy both pipeline definitions
deploy_pipeline(
    ingest_pipeline_id,
    {
        "properties": {
            "parameters": cfg["parameters"],
            "activities": cfg["ingest_activities"],
        }
    },
    "Ingest Bronze Pipeline",
)
deploy_pipeline(
    transform_pipeline_id,
    {"properties": {"activities": cfg["transform_activities"]}},
    "Sales Pipeline",
)
