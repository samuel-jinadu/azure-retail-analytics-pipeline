import requests
import json
import os

BASE_URL = "https://localhost:9443/v1"
HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {os.getenv("TOKEN")}"
}

if HEADERS["Authorization"] == "Bearer " or HEADERS["Authorization"] == "Bearer null":
    print("This script requires 'TOKEN' env var! You should ensure the mint-token.sh produced this env var!s")
    exit(1)

def make_workspace() -> str:
    workspace_name = "RetailAnalytics"
    print(f"Creating workspace: {workspace_name}")
    resp = requests.post(f"{BASE_URL}/workspaces", headers=HEADERS, json={"displayName": workspace_name}, verify=False)
    workspace = resp.json()
    workspace_id = workspace.get("id")
    print(f"Workspace ID: {workspace_id}")
    return workspace_id

def make_lakehouse(workspace_id: str) -> str:
    print("Creating Lakehouse...")
    resp = requests.post(f"{BASE_URL}/workspaces/{workspace_id}/items", headers=HEADERS, json={
        "displayName": "RetailLakehouse",
        "type": "Lakehouse"
    }, verify=False)
    lakehouse = resp.json()
    lakehouse_id = lakehouse.get("id")
    print(f"Lakehouse ID: {lakehouse_id}")
    return lakehouse_id

def make_warehouse(workspace_id: str) -> str:
    print("Creating Warehouse...")
    resp = requests.post(f"{BASE_URL}/workspaces/{workspace_id}/items", headers=HEADERS, json={
        "displayName": "RetailWarehouse",
        "type": "Warehouse"
    }, verify=False)
    warehouse = resp.json()
    warehouse_id = warehouse.get("id")
    print(f"Warehouse ID: {warehouse_id}")
    return warehouse_id

if __name__ == "__main__":
    workspace_id = make_workspace()
    make_lakehouse(workspace_id)
    make_warehouse(workspace_id)