import os
import time

import mssql_python

os.environ["MSSQL_PYTHON_NATIVE_PROVIDER"] = "mssql-odbc"

SQL_TOKEN = os.getenv("SQL_TOKEN")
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
        "SERVER=RetailAnalytics.127.0.0.1.nip.io,1433;DATABASE=RetailWarehouse;Encrypt=no;",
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
    print("Table dbo.BronzeSales created successfully.")

    cursor.execute("""
        IF OBJECT_ID('dbo.SilverSales', 'U') IS NULL
        CREATE TABLE dbo.SilverSales (
            OrderID INT,
            StoreID VARCHAR(50),
            Product VARCHAR(100),
            Quantity INT,
            UnitPrice DECIMAL(10, 2),
            TotalAmount DECIMAL(12, 2) -- New enriched column
        )
    """)
    print("Table dbo.SilverSales created successfully.")

    
    cursor.execute("""
        IF OBJECT_ID('dbo.WatermarkTable', 'U') IS NULL
        BEGIN
            CREATE TABLE dbo.WatermarkTable (
                TableName VARCHAR(100) PRIMARY KEY,
                LastWatermarkValue INT
            );
            -- Seed the table
            INSERT INTO dbo.WatermarkTable (TableName, LastWatermarkValue)
            VALUES ('SilverSales', 0);
        END
    """)
    print("Table dbo.WatermarkTable created successfully.")


    cursor.execute("""
        IF OBJECT_ID('dbo.ErrorLog', 'U') IS NULL
        CREATE TABLE dbo.ErrorLog (
            LogID INT IDENTITY(1,1) PRIMARY KEY,
            OrderID INT,
            ErrorReason VARCHAR(255),
            LoggedAt DATETIME DEFAULT GETDATE()
        )
    """)
    print("Table dbo.ErrorLog created successfully.")
except Exception as e:
    print(f"Database error: {e}")
