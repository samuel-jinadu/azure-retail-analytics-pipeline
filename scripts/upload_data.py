import os
import time
import urllib3
from azure.core.credentials import AccessToken
from azure.storage.blob import BlobServiceClient
from pathlib import Path

urllib3.disable_warnings()

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_PATH = SCRIPT_DIR.parent / "data" / "sales.csv"

ACCOUNT_URL = os.getenv("FABRIC_HOST")
STORAGE_TOKEN = os.getenv("STORAGE_TOKEN")

if not ACCOUNT_URL or not STORAGE_TOKEN:
    print("FABRIC_HOST or STORAGE_TOKEN missing!")
    exit(1)

class StaticTokenCredential:
    def __init__(self, token: str):
        self._token = token
    def get_token(self, *scopes, **kwargs) -> AccessToken:
        return AccessToken(self._token, int(time.time()) + 3600)

try:
    blob_service_client = BlobServiceClient(
        account_url=f"{ACCOUNT_URL}/onelake",
        credential=StaticTokenCredential(STORAGE_TOKEN),
        connection_verify=False
    )

    blob_client = blob_service_client.get_blob_client(
        container="RetailAnalytics",
        blob="RetailLakehouse.Lakehouse/Files/sales.csv"
    )

    with open(DATA_PATH, "rb") as data:
        blob_client.upload_blob(data, overwrite=True)

    print("Successfully uploaded sales.csv to OneLake!")
except Exception as e:
    print(f"Upload failed: {e}")
