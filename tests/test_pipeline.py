import os
import time

import mssql_python
import pytest

os.environ["MSSQL_PYTHON_NATIVE_PROVIDER"] = "mssql-odbc"

SQL_TOKEN = os.getenv("SQL_TOKEN")
WORKSPACE_NAME = os.getenv("WORKSPACE_NAME", "RetailAnalytics")

class StaticTokenProvider:
    def __init__(self, token: str):
        self._token = token
    def get_token(self, *scopes, **kwargs):
        return type("Token", (), {"token": self._token, "expires_on": int(time.time()) + 3600})()

@pytest.fixture(scope="module")
def db_cursor():
    conn = mssql_python.connect(
        f"SERVER={WORKSPACE_NAME}.127.0.0.1.nip.io,1433;DATABASE=RetailWarehouse;Encrypt=no;",
        token_provider=StaticTokenProvider(SQL_TOKEN),
        autocommit=True,
    )
    cursor = conn.cursor()
    yield cursor
    try:
        conn.close()
    except Exception:
        pass


def test_silver_sales_has_data(db_cursor):
    """Verify that the SilverSales table is populated."""
    db_cursor.execute("SELECT COUNT(*) FROM dbo.SilverSales")
    count = db_cursor.fetchone()[0]
    assert count > 0, "SilverSales table should have rows."

def test_watermark_advanced(db_cursor):
    """Verify that the watermark is greater than 0."""
    db_cursor.execute("SELECT LastWatermarkValue FROM dbo.WatermarkTable WHERE TableName = 'SilverSales'")
    watermark = db_cursor.fetchone()[0]
    assert watermark > 0, "Watermark should have advanced past 0."

def test_no_duplicates(db_cursor):
    """Verify that the incremental logic prevented duplicates."""
    db_cursor.execute("SELECT OrderID, COUNT(*) as cnt FROM dbo.SilverSales GROUP BY OrderID HAVING COUNT(*) > 1")
    duplicates = db_cursor.fetchall()
    assert len(duplicates) == 0, f"Found duplicate OrderIDs: {duplicates}"
