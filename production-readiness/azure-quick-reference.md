# Azure Infrastructure Quick Reference

## Quick Start Commands

### 1. Deploy Infrastructure
```bash
# Make scripts executable
chmod +x provision-azure-infrastructure.sh test-azure-deployment.sh

# Deploy production environment
./provision-azure-infrastructure.sh prod eastus

# Test deployment
./test-azure-deployment.sh prod eastus
```

### 2. Access Key Resources
```bash
# Set variables (replace with your actual names from deployment summary)
export RG_NAME="streaming-annotations-rg-prod-eastus"
export KEYVAULT_NAME="streaming-annotations-kv-prod-abcd"
export STORAGE_NAME="streamingannotationsstorprod12345"
export COSMOS_NAME="streaming-annotations-cosmos-prod-eastus"

# Get storage connection string
az keyvault secret show --vault-name $KEYVAULT_NAME --name "StorageConnectionString" --query "value" -o tsv

# Get Cosmos DB connection string  
az keyvault secret show --vault-name $KEYVAULT_NAME --name "CosmosConnectionString" --query "value" -o tsv

# Get OpenAI API key
az keyvault secret show --vault-name $KEYVAULT_NAME --name "OpenAIKey" --query "value" -o tsv
```

### 3. Verify Access from Internet
```bash
# Test storage account (should work)
curl -I https://$STORAGE_NAME.blob.core.windows.net/

# Test Cosmos DB (should fail - VNet only)
curl -I https://$COSMOS_NAME.documents.azure.com/

# Test Key Vault (should require auth)
curl -I https://$KEYVAULT_NAME.vault.azure.net/
```

## Resource Quick Access

### Storage Account Operations
```bash
# List containers
az storage container list --account-name $STORAGE_NAME

# Upload file to annotations container
az storage blob upload --account-name $STORAGE_NAME --container-name annotations --name test.txt --file ./test.txt

# Get blob URL
az storage blob url --account-name $STORAGE_NAME --container-name annotations --name test.txt
```

### Cosmos DB Operations
```bash
# List databases
az cosmosdb sql database list --account-name $COSMOS_NAME --resource-group $RG_NAME

# Query container
az cosmosdb sql container show --account-name $COSMOS_NAME --database-name annotations_db --name responses --resource-group $RG_NAME
```

### Container Registry Operations
```bash
# Login to registry
az acr login --name $ACR_NAME

# List repositories
az acr repository list --name $ACR_NAME

# Push image (example)
docker tag myapp:latest $ACR_NAME.azurecr.io/myapp:v1.0
docker push $ACR_NAME.azurecr.io/myapp:v1.0
```

## Troubleshooting Commands

### Check Resource Status
```bash
# Resource group overview
az resource list --resource-group $RG_NAME --output table

# Check specific resource
az storage account show --name $STORAGE_NAME --resource-group $RG_NAME --query "provisioningState"
az cosmosdb show --name $COSMOS_NAME --resource-group $RG_NAME --query "provisioningState"
```

### Network Diagnostics
```bash
# Check NSG rules
az network nsg rule list --resource-group $RG_NAME --nsg-name streaming-annotations-nsg-prod --output table

# Check subnet configuration
az network vnet subnet list --resource-group $RG_NAME --vnet-name streaming-annotations-vnet-prod --output table

# Test service endpoints
az network vnet subnet show --resource-group $RG_NAME --vnet-name streaming-annotations-vnet-prod --name cosmos-subnet --query "serviceEndpoints"
```

### RBAC Diagnostics
```bash
# Check my permissions
az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv) --resource-group $RG_NAME --output table

# Check specific resource permissions
az role assignment list --scope /subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RG_NAME/providers/Microsoft.Storage/storageAccounts/$STORAGE_NAME
```

## Common Environment Variables

### Development Setup
```bash
# Export for application use
export AZURE_STORAGE_CONNECTION_STRING=$(az keyvault secret show --vault-name $KEYVAULT_NAME --name "StorageConnectionString" --query "value" -o tsv)
export AZURE_COSMOS_CONNECTION_STRING=$(az keyvault secret show --vault-name $KEYVAULT_NAME --name "CosmosConnectionString" --query "value" -o tsv)
export AZURE_OPENAI_API_KEY=$(az keyvault secret show --vault-name $KEYVAULT_NAME --name "OpenAIKey" --query "value" -o tsv)
export APPLICATIONINSIGHTS_CONNECTION_STRING=$(az keyvault secret show --vault-name $KEYVAULT_NAME --name "ApplicationInsightsConnectionString" --query "value" -o tsv)

# Verify exports
echo "Storage: ${AZURE_STORAGE_CONNECTION_STRING:0:50}..."
echo "Cosmos: ${AZURE_COSMOS_CONNECTION_STRING:0:50}..."
echo "OpenAI: ${AZURE_OPENAI_API_KEY:0:20}..."
```

## Emergency Procedures

### Resource Recovery
```bash
# Check resource group activity log
az monitor activity-log list --resource-group $RG_NAME --start-time $(date -d '1 hour ago' --iso-8601) --query "[].{Time:eventTimestamp, Level:level, Operation:operationName.value, Status:status.value}"

# Restore deleted Key Vault (if soft-delete enabled)
az keyvault recover --name $KEYVAULT_NAME

# Check Cosmos DB backups
az cosmosdb sql restorable-database list --location eastus --instance-id $(az cosmosdb show --name $COSMOS_NAME --resource-group $RG_NAME --query instanceId -o tsv)
```

### Security Incident Response
```bash
# Rotate storage keys immediately
az storage account keys renew --name $STORAGE_NAME --key key1
az storage account keys renew --name $STORAGE_NAME --key key2

# Update Key Vault secrets with new keys
NEW_CONN_STR=$(az storage account show-connection-string --name $STORAGE_NAME --resource-group $RG_NAME --query connectionString -o tsv)
az keyvault secret set --vault-name $KEYVAULT_NAME --name "StorageConnectionString" --value "$NEW_CONN_STR"

# Check access logs
az monitor activity-log list --resource-group $RG_NAME --caller $(az ad signed-in-user show --query userPrincipalName -o tsv) --start-time $(date -d '24 hours ago' --iso-8601)
```

### Performance Issues
```bash
# Check Cosmos DB metrics
az monitor metrics list --resource /subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RG_NAME/providers/Microsoft.DocumentDB/databaseAccounts/$COSMOS_NAME --metric "TotalRequests" --interval PT1M

# Check storage account metrics
az monitor metrics list --resource /subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RG_NAME/providers/Microsoft.Storage/storageAccounts/$STORAGE_NAME --metric "Transactions" --interval PT5M
```

## Integration Points

### Application Configuration
```python
# Example Python configuration using retrieved secrets
import os
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

credential = DefaultAzureCredential()
client = SecretClient(vault_url=f"https://{os.getenv('KEYVAULT_NAME')}.vault.azure.net/", credential=credential)

# Get connection strings
storage_conn_str = client.get_secret("StorageConnectionString").value
cosmos_conn_str = client.get_secret("CosmosConnectionString").value
openai_key = client.get_secret("OpenAIKey").value
```

### Docker Configuration
```dockerfile
# Example Dockerfile with Azure integration
FROM python:3.11-slim

# Install Azure CLI for Key Vault access
RUN curl -sL https://aka.ms/InstallAzureCLIDeb | bash

# Set environment variables (will be populated by container runtime)
ENV KEYVAULT_NAME=""
ENV AZURE_CLIENT_ID=""
ENV AZURE_CLIENT_SECRET=""
ENV AZURE_TENANT_ID=""

# Application code
COPY . /app
WORKDIR /app
RUN pip install -r requirements.txt

CMD ["python", "app/main.py"]
```

### CI/CD Pipeline Variables
```yaml
# GitHub Actions secrets to configure
secrets:
  AZURE_CREDENTIALS: # Service principal JSON
  AZURE_RESOURCE_GROUP: # Resource group name
  AZURE_KEYVAULT_NAME: # Key Vault name
  AZURE_STORAGE_ACCOUNT: # Storage account name
  AZURE_CONTAINER_REGISTRY: # ACR name
```

## Monitoring Commands

### Real-time Monitoring
```bash
# Watch resource provisioning
watch -n 30 'az resource list --resource-group $RG_NAME --query "[].{Name:name, Type:type, State:properties.provisioningState}" --output table'

# Monitor test execution
tail -f azure-deployment-test-report-*.txt

# Watch application logs (if deployed)
az monitor app-insights query --app $APPINSIGHTS_NAME --analytics-query "traces | order by timestamp desc | limit 20"
```

### Cost Monitoring
```bash
# Get current month costs
az consumption usage list --start-date $(date +%Y-%m-01) --end-date $(date +%Y-%m-%d) --query "value[?contains(instanceName, '$RG_NAME')]"

# Estimate monthly costs
az consumption budget list --resource-group $RG_NAME
```

## Cleanup Commands

### Selective Cleanup
```bash
# Remove test resources only
az resource delete --ids $(az resource list --resource-group $RG_NAME --query "[?contains(name, 'test')].id" -o tsv)

# Clean up old container images
az acr repository list --name $ACR_NAME --query "[?contains(@, 'test')]" | xargs -I {} az acr repository delete --name $ACR_NAME --repository {} --yes
```

### Complete Cleanup
```bash
# WARNING: This deletes everything
az group delete --name $RG_NAME --yes --no-wait
```
