#!/usr/bin/env bash
set -euo pipefail

# 1. Install cron, curl, and jq (equivalent to cloud-init packages)
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq cron curl jq

# 2. Simulate the legacy store POS export file
cat << 'EOF' > /root/sales_export.csv
OrderID,StoreID,Product,Quantity,UnitPrice
2001,ST-04,Smartphone,2,800.00
EOF

# 3. Create the upload script (uses local Entra + OneLake REST API)
cat << 'EOF' > /usr/local/bin/upload_sales.sh
#!/usr/bin/env bash
set -euo pipefail

STORAGE_TOKEN=$(curl -sk "${OAUTH_HOST}/${TENANT_ID}/oauth2/v2.0/token" \
  -d grant_type=client_credentials \
  -d client_id="${CLIENT_ID}" \
  -d client_secret="${CLIENT_SECRET}" \
  -d scope="https://storage.azure.com/.default" | jq -r .access_token)

FILENAME="sales_$(date +%Y%m%d).csv"
ONELAKE_URL="${FABRIC_HOST}/onelake/RetailAnalytics/RetailLakehouse.Lakehouse/Files/${FILENAME}"

# Create file in OneLake (ADLS Gen2 REST API)
curl -sk -X PUT "${ONELAKE_URL}?resource=file" \
  -H "Authorization: Bearer ${STORAGE_TOKEN}" \
  -H "Content-Length: 0"

# Append CSV content
FILE_SIZE=$(wc -c < /root/sales_export.csv | tr -d ' ')
curl -sk -X PATCH "${ONELAKE_URL}?action=append&position=0" \
  -H "Authorization: Bearer ${STORAGE_TOKEN}" \
  -H "Content-Type: text/csv" \
  --data-binary @/root/sales_export.csv

# Flush (commit) file
curl -sk -X PATCH "${ONELAKE_URL}?action=flush&position=${FILE_SIZE}" \
  -H "Authorization: Bearer ${STORAGE_TOKEN}" \
  -H "Content-Length: 0"
EOF

chmod +x /usr/local/bin/upload_sales.sh

# 4. Schedule daily 2:00 AM cron job (and export container env vars so cron can read them)
printenv | grep -E '^(OAUTH_HOST|FABRIC_HOST|TENANT_ID|CLIENT_ID|CLIENT_SECRET)=' >> /etc/environment
echo "0 2 * * * root /usr/local/bin/upload_sales.sh >> /var/log/cron.log 2>&1" > /etc/cron.d/legacy-store-export
chmod 0644 /etc/cron.d/legacy-store-export
