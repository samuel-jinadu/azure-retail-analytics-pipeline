import os
import time

import mssql_python

os.environ["MSSQL_PYTHON_NATIVE_PROVIDER"] = "mssql-odbc"

SQL_TOKEN = os.getenv("SQL_TOKEN")
WORKSPACE_NAME = os.getenv("WORKSPACE_NAME", "RetailAnalytics")

if not SQL_TOKEN:
    print("SQL_TOKEN missing!")
    exit(1)


class StaticTokenProvider:
    def __init__(self, token: str):
        self._token = token

    def get_token(self, *scopes, **kwargs):
        return type(
            "Token", (), {"token": self._token, "expires_on": int(time.time()) + 3600}
        )()


try:
    conn = mssql_python.connect(
        f"SERVER={WORKSPACE_NAME}.127.0.0.1.nip.io,1433;DATABASE=RetailWarehouse;Encrypt=no;",
        token_provider=StaticTokenProvider(SQL_TOKEN),
        autocommit=True,
    )
    cursor = conn.cursor()
    cursor.execute("""
        IF OBJECT_ID('dbo.BronzeSales', 'U') IS NULL
        CREATE TABLE dbo.BronzeSales (
            OrderID INT,
            StoreID VARCHAR(50),
            Product VARCHAR(100),
            Quantity INT,
            UnitPrice DECIMAL(10, 2)
        )
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.SilverSales', 'U') IS NULL
        CREATE TABLE dbo.SilverSales (
            OrderID INT,
            StoreID VARCHAR(50),
            Product VARCHAR(100),
            Quantity INT,
            UnitPrice DECIMAL(10, 2),
            TotalAmount DECIMAL(12, 2)
        )
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.WatermarkTable', 'U') IS NULL
        BEGIN
            CREATE TABLE dbo.WatermarkTable (
                TableName VARCHAR(100) PRIMARY KEY,
                LastWatermarkValue INT
            );
            INSERT INTO dbo.WatermarkTable (TableName, LastWatermarkValue)
            VALUES ('SilverSales', 0);
        END
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.ErrorLog', 'U') IS NULL
        CREATE TABLE dbo.ErrorLog (
            LogID INT IDENTITY(1,1) PRIMARY KEY,
            OrderID INT,
            ErrorReason VARCHAR(255),
            LoggedAt DATETIME DEFAULT GETDATE()
        )
    """)
    print(f"Tables verified in {WORKSPACE_NAME}.RetailWarehouse.")
except Exception as e:
    print(f"Database error: {e}")
