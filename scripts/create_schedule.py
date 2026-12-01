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


def yaml_to_json(yaml_path: str | Path, **variables: str) -> str:
    raw_yaml = Path(yaml_path).read_text(encoding="utf-8")
    rendered_yaml = Template(raw_yaml).substitute(**variables)
    return yaml.safe_load(rendered_yaml)


urllib3.disable_warnings()

WORKSPACE_ID = get_or_create_workspace(WORKSPACE_NAME)
PIPELINE_ID = get_or_create_item(WORKSPACE_ID, "Sales Pipeline", "DataPipeline")
SCRIPT_DIR = Path(__file__).resolve().parent
SCHEDULE_YAML_PATH = SCRIPT_DIR / "config" / "schedule.yaml"

# Create a Daily schedule that runs at 02:00 AM
schedule_payload = yaml_to_json(SCHEDULE_YAML_PATH)

resp = requests.post(
    f"{BASE_URL}/workspaces/{WORKSPACE_ID}/items/{PIPELINE_ID}/jobs/Pipeline/schedules",
    headers=get_headers(),
    json=schedule_payload,
    verify=False,
)
print("Schedule creation:", resp.status_code, resp.text)
