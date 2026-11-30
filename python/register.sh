
GRAPH_TOKEN=$(curl -sk "${OAUTH_HOST}/${TENANT_ID}/oauth2/v2.0/token" \
  -d grant_type=client_credentials \
  -d client_id="${CLIENT_ID}" \
  -d client_secret="${CLIENT_SECRET}" \
  -d scope="https://graph.microsoft.com/.default" | jq -r .access_token)


curl -sk -X POST "${OAUTH_HOST}/graph/v1.0/applications" \
  -H "Authorization: Bearer ${GRAPH_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "displayName": "Azure SQL Database",
    "identifierUris": ["https://database.windows.net"]
  }' | jq .
