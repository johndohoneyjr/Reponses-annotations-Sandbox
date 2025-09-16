# Azure Infrastructure Provisioning Documentation

## Overview

This document provides comprehensive guidance for provisioning and validating Azure infrastructure for the Streaming Annotations API production environment. The infrastructure follows Azure best practices with proper network isolation, security configurations, and RBAC permissions.

## Architecture Overview

### Network Design
```
Azure Virtual Network (10.0.0.0/16)
├── Storage Subnet (10.0.1.0/24) - Internet + VNet access
├── Cosmos Subnet (10.0.2.0/24) - VNet access only
├── AI Services Subnet (10.0.3.0/24) - Internet + VNet access  
├── Container Registry Subnet (10.0.4.0/24) - Internet + VNet access
├── Key Vault Subnet (10.0.5.0/24) - Internet + VNet access
└── App Service Subnet (10.0.6.0/24) - Delegated to Microsoft.Web/serverFarms
```

### Security Model
- **Public Resources**: Storage Account, AI Services, Container Registry, Key Vault
- **Private Resources**: Cosmos DB (VNet access only)
- **Network Security Groups**: Allow internet HTTPS/HTTP, full VNet internal communication
- **RBAC**: Principle of least privilege with specific role assignments
- **Secrets Management**: All connection strings and keys stored in Key Vault

## Prerequisites

### Local Development Environment
```bash
# Required tools
brew install azure-cli     # Azure CLI
brew install curl          # HTTP testing
brew install jq           # JSON processing
brew install bc           # Calculator for performance tests

# Optional but recommended
brew install --cask docker  # For container registry testing
```

### Azure Requirements
- Azure subscription with sufficient quotas
- User account with following permissions:
  - Contributor role on subscription or resource group
  - User Access Administrator (for RBAC assignments)
  - Key Vault Administrator (for Key Vault operations)

### Login and Setup
```bash
# Login to Azure
az login

# Set default subscription (if needed)
az account set --subscription "Your-Subscription-Name"

# Verify login
az account show
```

## Infrastructure Components

### Core Services

| Service | Access Model | Purpose |
|---------|-------------|---------|
| **Storage Account** | Public Internet + VNet | File storage, blob containers, static content |
| **Cosmos DB** | VNet Only | Primary database, document storage |
| **Azure AI Foundry** | Public Internet + VNet | AI orchestration, model management |
| **OpenAI Service** | Public Internet + VNet | Language model API access |
| **Application Insights** | Public Internet + VNet | Application monitoring, telemetry |
| **Log Analytics** | Public Internet + VNet | Centralized logging, queries |
| **Container Registry** | Public Internet + VNet | Docker image storage |
| **Key Vault** | Public Internet + VNet | Secrets, keys, certificates |

### Networking Components

| Component | Configuration | Purpose |
|-----------|--------------|---------|
| **Virtual Network** | 10.0.0.0/16 | Network isolation and segmentation |
| **Subnets** | /24 per service | Service isolation within VNet |
| **NSG Rules** | HTTPS/HTTP + VNet | Traffic control and security |
| **Service Endpoints** | Per service type | Optimized Azure service access |

## Usage Instructions

### 1. Infrastructure Provisioning

#### Basic Deployment
```bash
# Make scripts executable
chmod +x provision-azure-infrastructure.sh
chmod +x test-azure-deployment.sh

# Deploy to production in East US
./provision-azure-infrastructure.sh prod eastus

# Deploy to staging in West US 2
./provision-azure-infrastructure.sh staging westus2
```

#### Custom Environment Variables
```bash
# Set environment variables for customization
export PROJECT_NAME="my-streaming-api"
export LOCATION="centralus"
export ENVIRONMENT="prod"

./provision-azure-infrastructure.sh $ENVIRONMENT $LOCATION
```

#### Script Parameters
- `environment` (default: prod): Environment suffix for resources
- `location` (default: eastus): Azure region for deployment

### 2. Post-Deployment Testing

#### Run All Tests
```bash
# Test production deployment
./test-azure-deployment.sh prod eastus

# Test staging deployment  
./test-azure-deployment.sh staging westus2
```

#### Individual Test Categories
```bash
# Source the test script for individual function access
source ./test-azure-deployment.sh prod eastus

# Run specific test categories
test_storage_account_access
test_cosmos_db_access
test_security_configurations
```

## Generated Resources

### Resource Naming Convention
```
<project>-<service>-<environment>-<region>

Examples:
- streaming-annotations-rg-prod-eastus (Resource Group)
- streaming-annotations-vnet-prod (Virtual Network)
- streaming-annotations-cosmos-prod-eastus (Cosmos DB)
```

### Unique Resource Names
Some services require globally unique names with random suffixes:
```
<project><service><environment><random>

Examples:
- streamingannotationsstorprod12345 (Storage Account)
- streamingannotationsacrprod67890 (Container Registry)
- streaming-annotations-kv-prod-abcd (Key Vault)
```

## Security Configuration

### RBAC Role Assignments

| Resource Type | Role | Justification |
|---------------|------|--------------|
| Storage Account | Storage Blob Data Contributor | Read/write blob operations |
| Cosmos DB | Cosmos DB Built-in Data Contributor | Database operations |
| AI Services | Cognitive Services OpenAI User | AI model access |
| Container Registry | AcrPush | Image push/pull operations |
| Key Vault | Key Vault Administrator | Full secret management |
| Application Insights | Application Insights Component Contributor | Telemetry configuration |

### Network Security Groups

#### Allowed Traffic
```bash
# Internet to VNet
Priority 100: Allow HTTPS (443) from Internet
Priority 110: Allow HTTP (80) from Internet

# VNet Internal
Priority 200: Allow All traffic within VNet (10.0.0.0/16)
```

#### Service Endpoints
Each subnet has appropriate service endpoints configured:
- Storage Subnet: Microsoft.Storage
- Cosmos Subnet: Microsoft.AzureCosmosDB
- AI Subnet: Microsoft.CognitiveServices
- ACR Subnet: Microsoft.ContainerRegistry
- Key Vault Subnet: Microsoft.KeyVault

### Access Patterns

#### From Development Laptop (Internet)
✅ **Accessible Services:**
- Storage Account (with authentication)
- AI Services (with API key)
- Container Registry (with login)
- Key Vault (with RBAC)

❌ **Restricted Services:**
- Cosmos DB (VNet access only)

#### From Within VNet
✅ **All services accessible** with proper authentication

## Secrets Management

### Stored Secrets
All connection strings and keys are automatically stored in Key Vault:

| Secret Name | Contents |
|-------------|----------|
| `StorageConnectionString` | Full storage account connection string |
| `CosmosConnectionString` | Cosmos DB connection string |
| `AzureAIKey` | AI Foundry service key |
| `OpenAIKey` | OpenAI service API key |
| `ApplicationInsightsConnectionString` | App Insights connection string |
| `ACRPassword` | Container registry admin password |

### Accessing Secrets
```bash
# List all secrets
az keyvault secret list --vault-name <keyvault-name>

# Get specific secret
az keyvault secret show --vault-name <keyvault-name> --name "StorageConnectionString"

# Use in application (example)
STORAGE_CONN=$(az keyvault secret show --vault-name <keyvault-name> --name "StorageConnectionString" --query "value" -o tsv)
```

## Testing and Validation

### Test Categories

#### 1. Infrastructure Tests
- Resource existence validation
- Network configuration verification
- Service endpoint configuration

#### 2. Access Tests  
- Internet accessibility for public resources
- VNet-only access for Cosmos DB
- Authentication and authorization validation

#### 3. Security Tests
- RBAC permission verification
- Network security group validation
- Service isolation testing

#### 4. Integration Tests
- End-to-end workflow simulation
- Secret retrieval and usage
- Cross-service communication

#### 5. Performance Tests
- Response time baselines
- Network latency validation
- Service availability checks

### Test Results Interpretation

#### Success Indicators
- All public resources accessible from internet with authentication
- Cosmos DB isolated to VNet (public access disabled)
- All secrets properly stored in Key Vault
- RBAC permissions correctly assigned
- Network security groups functioning

#### Common Issues and Solutions

**Storage Account Access Issues:**
```bash
# Check public access settings
az storage account show --name <storage-name> --query "allowBlobPublicAccess"

# Verify network rules
az storage account network-rule list --account-name <storage-name>
```

**Cosmos DB Connection Issues:**
```bash
# Verify VNet configuration
az cosmosdb show --name <cosmos-name> --query "publicNetworkAccess"

# Check virtual network rules
az cosmosdb network-rule list --name <cosmos-name>
```

**Key Vault Access Issues:**
```bash
# Check RBAC assignments
az role assignment list --assignee <user-id> --scope <keyvault-id>

# Verify network access
az keyvault show --name <keyvault-name> --query "properties.networkAcls"
```

## Troubleshooting

### Common Provisioning Issues

#### Resource Naming Conflicts
```bash
# Error: Storage account name already exists
# Solution: Names include random suffix, try re-running script

# Error: Key Vault name already exists  
# Solution: Names include random suffix, try re-running script
```

#### Permission Issues
```bash
# Error: Insufficient permissions for RBAC assignment
# Solution: Ensure user has User Access Administrator role

# Check current permissions
az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv)
```

#### Network Configuration Issues
```bash
# Error: Subnet creation failed
# Solution: Check address space conflicts

# Verify VNet configuration
az network vnet show --name <vnet-name> --query "addressSpace.addressPrefixes"
```

### Testing Issues

#### Connection Timeouts
```bash
# Increase timeout for slow connections
export AZURE_CLI_TIMEOUT=300

# Test specific service connectivity
curl -I --max-time 30 <service-endpoint>
```

#### Authentication Failures
```bash
# Refresh Azure CLI token
az account get-access-token --refresh

# Re-authenticate if needed
az logout && az login
```

## Production Deployment Integration

### Environment Configuration
After successful provisioning, update your application configuration:

```bash
# Get deployment summary
cat streaming-annotations-prod-deployment-summary.txt

# Extract key values for application configuration
STORAGE_NAME=$(grep "Storage Account:" streaming-annotations-prod-deployment-summary.txt | cut -d' ' -f3)
COSMOS_NAME=$(grep "Cosmos DB:" streaming-annotations-prod-deployment-summary.txt | cut -d' ' -f3)
KEYVAULT_NAME=$(grep "Key Vault:" streaming-annotations-prod-deployment-summary.txt | cut -d' ' -f3)
```

### CI/CD Integration
Use the generated resource names in your deployment pipelines:

```yaml
# GitHub Actions example
env:
  AZURE_RESOURCE_GROUP: streaming-annotations-rg-prod-eastus
  AZURE_KEYVAULT_NAME: ${{ secrets.AZURE_KEYVAULT_NAME }}
  AZURE_STORAGE_ACCOUNT: ${{ secrets.AZURE_STORAGE_ACCOUNT }}
```

### Application Configuration
Reference the production readiness guide for integrating with these resources:
- Update `app/services.py` to use real Azure services
- Configure connection strings from Key Vault
- Enable Application Insights monitoring
- Set up Cosmos DB collections and indexes

## Maintenance and Updates

### Regular Maintenance Tasks
```bash
# Update resource tags
az group update --name <resource-group> --tags environment=prod version=1.1

# Review RBAC assignments (quarterly)
az role assignment list --resource-group <resource-group>

# Check resource costs
az consumption usage list --start-date $(date -d "30 days ago" +%Y-%m-%d) --end-date $(date +%Y-%m-%d)
```

### Security Updates
```bash
# Rotate storage account keys
az storage account keys renew --name <storage-name> --key key1

# Update Key Vault secrets
az keyvault secret set --vault-name <keyvault-name> --name "StorageConnectionString" --value <new-value>

# Review and update NSG rules
az network nsg rule list --resource-group <resource-group> --nsg-name <nsg-name>
```

### Scaling Considerations
```bash
# Monitor Cosmos DB throughput
az cosmosdb sql container throughput show --account-name <cosmos-name> --database-name annotations_db --name responses

# Scale storage account performance tier
az storage account update --name <storage-name> --sku Standard_GRS

# Review AI service quotas
az cognitiveservices account list-usage --name <openai-name>
```

## Support and Documentation

### Additional Resources
- [Azure Virtual Network Documentation](https://docs.microsoft.com/en-us/azure/virtual-network/)
- [Azure Cosmos DB Security](https://docs.microsoft.com/en-us/azure/cosmos-db/security)
- [Azure Key Vault Best Practices](https://docs.microsoft.com/en-us/azure/key-vault/general/best-practices)
- [Azure RBAC Documentation](https://docs.microsoft.com/en-us/azure/role-based-access-control/)

### Getting Help
If you encounter issues:
1. Review the generated test report for specific error messages
2. Check Azure Activity Log for detailed error information
3. Validate prerequisites and permissions
4. Consult Azure documentation for service-specific guidance

### Script Customization
Both scripts are designed to be customizable. Key areas for modification:
- Resource naming conventions (variables section)
- Network address spaces (CIDR configurations)
- Security rules (NSG rule creation)
- RBAC role assignments (permission configuration)
- Test validation criteria (test functions)
