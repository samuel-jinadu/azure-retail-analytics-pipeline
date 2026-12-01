import os

import requests
import urllib3

urllib3.disable_warnings()

BASE_URL = f"{os.getenv("FABRIC_HOST")}/v1"


def get_headers() -> dict:
    token = os.getenv("TOKEN")
    if not token or token == "null":
        raise RuntimeError("Missing TOKEN env var! Run: source ./python/mint-tokens.sh")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }


def get_or_create_workspace(display_name: str = "RetailAnalytics") -> str:
    headers = get_headers()
    # 1. Check if it already exists
    workspaces = (
        requests.get(f"{BASE_URL}/workspaces", headers=headers, verify=False)
        .json()
        .get("value", [])
    )
    for ws in workspaces:
        if ws["displayName"] == display_name:
            return ws["id"]

    # 2. Create only if missing
    resp = requests.post(
        f"{BASE_URL}/workspaces",
        headers=headers,
        json={"displayName": display_name},
        verify=False,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def get_or_create_item(workspace_id: str, display_name: str, item_type: str) -> str:
    headers = get_headers()
    # 1. Check existing items in workspace
    items = (
        requests.get(
            f"{BASE_URL}/workspaces/{workspace_id}/items", headers=headers, verify=False
        )
        .json()
        .get("value", [])
    )
    for item in items:
        if item["displayName"] == display_name and item["type"] == item_type:
            return item["id"]

    # 2. Create only if missing
    resp = requests.post(
        f"{BASE_URL}/workspaces/{workspace_id}/items",
        headers=headers,
        json={"displayName": display_name, "type": item_type},
        verify=False,
    )
    resp.raise_for_status()
    return resp.json()["id"]


if __name__ == "__main__":
    WORKSPACE_ID = get_or_create_workspace("RetailAnalytics")
    get_or_create_item(WORKSPACE_ID, "RetailLakehouse", "Lakehouse")
    get_or_create_item(WORKSPACE_ID, "RetailWarehouse", "Warehouse")
