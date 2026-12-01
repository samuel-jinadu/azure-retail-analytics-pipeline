# Azure Retail Analytics Pipeline

A local, end-to-end **medallion architecture** (Bronze → Silver) data pipeline built on top of the [Azure Fabric Emulator](https://github.com/calvinchengx/fabric-emulator). The project simulates a legacy retail store uploading daily POS exports to OneLake, then ingests and transforms them into a curated Silver layer in a Fabric Warehouse — all running on `localhost` with no real Azure subscription required.

---

## ✨ What this project demonstrates

| Concept | Implementation |
|---|---|
| **Legacy system simulation** | Docker container ("legacy store VM") running cron, pushing CSVs to OneLake via ADLS Gen2 REST API |
| **Medallion architecture** | `BronzeSales` (raw) → `SilverSales` (cleaned, with `TotalAmount`) |
| **Incremental loading** | Watermark table prevents duplicate ingestion |
| **Data quality** | Bad rows (negative qty/price) routed to `ErrorLog` |
| **Orchestration** | Fabric Data Pipelines (Copy + Script activities) triggered via REST |
| **Scheduling** | Daily 02:00 UTC Fabric pipeline schedule |
| **IaC** | Terraform provisions the legacy store container |
| **Testing** | Pytest integration tests against the live warehouse |
| **Multi-environment** | Idempotent `deploy_to_prod.py` for a `RetailAnalytics_PROD` workspace |

---

## 🏗 Architecture

```
┌──────────────────────┐        ┌────────────────────────────────────────┐
│  legacy-store-vm     │        │        Fabric Emulator (localhost)     │
│  (Docker, cron)      │        │                                        │
│                      │        │  ┌──────────┐   ┌──────────────────┐   │
│  Every day @ 02:00   │        │  │  Entra   │   │  Fabric / OneLake│   │
│  ────────────────►   │  OAuth │  │  :8443   │   │  :9443           │   │
│  upload_sales.sh     │───────►│  └──────────┘   └────────┬─────────┘   │
│  (ADLS Gen2 REST)    │        │                          │             │
└──────────────────────┘        │        RetailLakehouse.Lakehouse       │
                                │         /Files/sales_YYYYMMDD.csv      │
                                │                          │             │
                                │              ┌───────────▼───────────┐ │
                                │              │ Ingest Bronze Pipeline│ │
                                │              │  (Copy → BronzeSales) │ │
                                │              └───────────┬───────────┘ │
                                │                          │             │
                                │              ┌───────────▼───────────┐ │
                                │              │  Sales Pipeline       │ │
                                │              │  (SQL transform)      │ │
                                │              │  Bronze → Silver      │ │
                                │              └───────────────────────┘ │
                                │                                        │
                                │        SQL Server :1433                │
                                │        RetailWarehouse                 │
                                └────────────────────────────────────────┘
```

**Data flow:** CSV export → OneLake `Files/` → `dbo.BronzeSales` → watermark + quality checks → `dbo.SilverSales` (with `TotalAmount`), bad rows → `dbo.ErrorLog`.

---

## 📋 Prerequisites

- **Docker** (with Docker-in-Docker if using a Dev Container)
- **Python ≥ 3.12** and [**uv**](https://github.com/astral-sh/uv)
- **Terraform ≥ 1.0**
- **Git**
- **bash**, `curl`, `jq`

> 💡 The easiest path is the included **Dev Container / GitHub Codespace**, which installs everything via `.devcontainer/install.sh`.

---

## 🚀 Quick start

### Option A — Dev Container / Codespace (recommended)

Open the repo in a Dev Container (or launch a Codespace). The `postCreateCommand` will:

1. Install Python dependencies via `uv sync`
2. Clone and boot the Fabric emulator (`make up PROFILE="--profile governance --profile airflow"`)
3. Provision the simulated legacy store container via Terraform

Then run the pipeline end-to-end:

```bash
./run.sh
```

### Option B — Manual setup

```bash
git clone https://github.com/samuel-jinadu/azure-retail-analytics-pipeline.git
cd azure-retail-analytics-pipeline

# 1. Python deps
uv sync

# 2. Boot the Fabric emulator
git clone https://github.com/calvinchengx/fabric-emulator
cd fabric-emulator
make doctor
make up PROFILE="--profile governance --profile airflow"
make status
cd ..

# 3. Provision the legacy store container (Terraform)
cd terraform
terraform init
terraform apply -auto-approve
cd ..

# 4. Run the pipeline
./run.sh
```

Once up, the following endpoints are available:

| Port | Service |
|---|---|
| `8443` | Entra (OAuth) Emulator |
| `8444` | Key Vault Emulator |
| `8445` | ARM Emulator |
| `9443` | Fabric Emulator & Portal |
| `1433` | SQL Server Warehouse |
| `8085` | Airflow UI |
| `8585` | OpenMetadata UI |

---

## 🔧 Configuration

Environment variables live in `scripts/.env`:

```dotenv
OAUTH_HOST=https://localhost:8443
TENANT_ID=6f89cf12-978b-4d23-ac18-9ef0c127cf87
CLIENT_ID=00d88624-f0d7-46f6-a641-6232c2608928
CLIENT_SECRET=daemon-app-secret
SCOPE=https://api.fabric.microsoft.com/.default
FABRIC_HOST=https://localhost:9443
```

Terraform variables (see `terraform/variables.tf`) control the legacy store container name and the emulator hosts.

---

## 🧭 How it works

### 1. Legacy store simulation (`terraform/`)
Terraform starts an `ubuntu:22.04` container with host networking and a cloud-init script that:

- Installs `cron`, `curl`, `jq`
- Writes a sample `sales_export.csv`
- Installs `/usr/local/bin/upload_sales.sh`, which:
  1. Obtains a **storage scope** token from Entra
  2. Creates a file in OneLake using the ADLS Gen2 REST API (`PUT ?resource=file`)
  3. Appends CSV bytes (`PATCH ?action=append&position=0`)
  4. Commits the file (`PATCH ?action=flush&position=<size>`)
- Schedules it daily at **02:00** via `/etc/cron.d/legacy-store-export`

Trigger a manual upload:

```bash
docker exec legacy-store-vm /usr/local/bin/upload_sales.sh
```

### 2. Orchestration (`scripts/orchestrate.sh`)
The script chains together:

| Step | Script | Purpose |
|---|---|---|
| 1 | `mint-tokens.sh` | Acquire Fabric, Storage, Graph, and SQL tokens |
| 2 | `fabric_resources.py` | Idempotently create workspace, Lakehouse, Warehouse, Pipelines |
| 3 | `create_tables.py` | Create `BronzeSales`, `SilverSales`, `WatermarkTable`, `ErrorLog` |
| 4 | `upload_data.py` | Seed OneLake with `data/sales.csv` |
| 5 | `run_pipeline.py` | Trigger Ingest + Transform pipelines per CSV |
| 6 | `create_schedule.py` | Register a daily 02:00 UTC Fabric schedule |
| 7 | `pytest tests` | Run integration tests |

### 3. Pipelines (`scripts/config/pipeline.yaml`)
- **Ingest Bronze Pipeline** — `CheckFileExists` (Validation) → `CopyBlobToSQL` (Copy: Lakehouse CSV → `dbo.BronzeSales` with overwrite).
- **Sales Pipeline** — a `Script` activity that:
  1. Loads Lakehouse `BronzeSales` into Warehouse `dbo.BronzeSales`
  2. Logs invalid rows (`Quantity <= 0 OR UnitPrice <= 0`) into `dbo.ErrorLog`
  3. Reads `WatermarkTable.LastWatermarkValue`
  4. Inserts rows where `OrderID > @LastWatermark` into `dbo.SilverSales` with computed `TotalAmount`
  5. Advances the watermark to `MAX(OrderID)`
  6. Truncates `dbo.BronzeSales`

### 4. Scheduling (`scripts/config/schedule.yaml`)
Daily at **02:00 UTC** from `2026-12-01` to `2027-12-31`, registered against the `Sales Pipeline`.

---

## 🧪 Tests

```bash
uv run pytest tests -v
```

Requires the environment variables set by `mint-tokens.sh` (`SQL_TOKEN`, optionally `WORKSPACE_NAME`).

| Test | Asserts |
|---|---|
| `test_silver_sales_has_data` | `SilverSales` has rows |
| `test_watermark_advanced` | `WatermarkTable.LastWatermarkValue > 0` |
| `test_no_duplicates` | No duplicate `OrderID`s in `SilverSales` |

---

## 🚢 Deploying to "production"

Deploy the exact same pipeline definitions into a separate `RetailAnalytics_PROD` workspace:

```bash
source scripts/mint-tokens.sh
uv run scripts/deploy_to_prod.py
```

The script is idempotent — it creates or reuses the workspace, Lakehouse, Warehouse, and both pipelines.

---

## 📁 Project structure

```
.
├── .devcontainer/          # Dev Container / Codespaces bootstrap
│   ├── devcontainer.json
│   └── install.sh
├── data/
│   └── sales.csv           # Sample seed data
├── scripts/
│   ├── .env                # Local env vars (OAuth / Fabric hosts)
│   ├── config/
│   │   ├── pipeline.yaml   # Ingest + transform pipeline definitions
│   │   └── schedule.yaml   # Daily 02:00 UTC schedule
│   ├── mint-tokens.sh      # Acquire OAuth tokens
│   ├── fabric_resources.py # Idempotent workspace/item creation
│   ├── create_tables.py    # Warehouse DDL
│   ├── upload_data.py      # Seed OneLake
│   ├── run_pipeline.py     # Trigger + poll pipelines
│   ├── create_schedule.py  # Register schedule
│   ├── deploy_to_prod.py   # Deploy to PROD workspace
│   └── orchestrate.sh      # End-to-end orchestration
├── terraform/
│   ├── main.tf             # Legacy store container
│   ├── cloud-init.sh       # Container bootstrap + upload script
│   ├── variables.tf
│   └── outputs.tf
├── tests/
│   └── test_pipeline.py    # Integration tests
├── run.sh                  # Convenience wrapper for orchestrate.sh
├── setup.sh                # Manual environment bootstrap
├── pyproject.toml
└── LICENSE
```

---

## 🛠 Troubleshooting

| Symptom | Fix |
|---|---|
| `Missing TOKEN env var` | Run `source scripts/mint-tokens.sh` before Python scripts |
| `SQL_TOKEN missing!` | Re-run `scripts/mint-tokens.sh` (tokens expire hourly) |
| Emulator not reachable | `cd fabric-emulator && make status` and check `make doctor` |
| Pipeline stuck in `Running` | Check the Fabric portal at `https://localhost:9443` |
| `docker exec: container not found` | Re-run `terraform apply` in `terraform/` |
| Ports busy | Stop other dev containers or free ports `1433, 8443, 9443` |

---

## 🧹 Teardown

```bash
# Stop the Fabric emulator
cd fabric-emulator && make down

# Remove the legacy store container
cd terraform && terraform destroy -auto-approve
```

---

## 📄 License

[MIT](LICENSE) © 2026 samuel-jinadu