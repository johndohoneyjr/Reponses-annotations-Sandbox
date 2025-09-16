# Production-Ready Azure Infrastructure

This folder contains everything needed to provision and validate a complete Azure infrastructure for the Streaming Annotations API production environment.

## 📁 Contents

### Scripts
- **`provision-azure-infrastructure.sh`** - Complete Azure infrastructure provisioning script
- **`test-azure-deployment.sh`** - Comprehensive post-deployment validation script

### Documentation
- **`production_readiness.md`** - Complete production migration guide from prototype to enterprise
- **`azure-infrastructure-guide.md`** - Detailed infrastructure provisioning documentation
- **`azure-quick-reference.md`** - Quick commands and troubleshooting reference

## 🚀 Quick Start

### 1. Prerequisites
```bash
# Install required tools
brew install azure-cli curl jq bc

# Login to Azure
az login

# Verify permissions
az account show
```

### 2. Deploy Infrastructure
```bash
# Make scripts executable (already done)
chmod +x *.sh

# Deploy production environment in East US
./provision-azure-infrastructure.sh prod eastus

# Test the deployment
./test-azure-deployment.sh prod eastus
```

### 3. Verify Results
After successful deployment, you'll have:
- ✅ Complete Azure infrastructure with proper networking
- ✅ All secrets stored securely in Key Vault
- ✅ RBAC permissions configured correctly
- ✅ Network security groups protecting resources
- ✅ Cosmos DB isolated to VNet (private access)
- ✅ Other services accessible from internet (with authentication)

## 🏗️ Infrastructure Overview

### Deployed Resources
```
Resource Group: streaming-annotations-rg-{env}-{location}
├── Virtual Network (10.0.0.0/16)
│   ├── Storage Subnet (10.0.1.0/24)
│   ├── Cosmos Subnet (10.0.2.0/24) 
│   ├── AI Services Subnet (10.0.3.0/24)
│   ├── Container Registry Subnet (10.0.4.0/24)
│   ├── Key Vault Subnet (10.0.5.0/24)
│   └── App Service Subnet (10.0.6.0/24)
├── Storage Account (Public Internet Access)
├── Cosmos DB (VNet Access Only)
├── Azure AI Foundry Hub
├── OpenAI Service
├── Application Insights
├── Log Analytics Workspace
├── Container Registry
├── Key Vault
└── Network Security Groups
```

### Access Model
- **🌐 Public Access**: Storage, AI Services, Container Registry, Key Vault
- **🔒 Private Access**: Cosmos DB (VNet only)
- **🛡️ Security**: NSG rules, RBAC permissions, service endpoints

## 📋 Usage Examples

### Deploy Different Environments
```bash
# Production in East US
./provision-azure-infrastructure.sh prod eastus

# Staging in West US 2  
./provision-azure-infrastructure.sh staging westus2

# Development in Central US
./provision-azure-infrastructure.sh dev centralus
```

### Access Secrets from Key Vault
```bash
# Get all connection strings (replace with actual Key Vault name)
KEYVAULT_NAME="streaming-annotations-kv-prod-abcd"

# Storage connection string
az keyvault secret show --vault-name $KEYVAULT_NAME --name "StorageConnectionString" --query "value" -o tsv

# Cosmos DB connection string
az keyvault secret show --vault-name $KEYVAULT_NAME --name "CosmosConnectionString" --query "value" -o tsv

# OpenAI API key
az keyvault secret show --vault-name $KEYVAULT_NAME --name "OpenAIKey" --query "value" -o tsv
```

### Verify Internet vs VNet Access
```bash
# These should work from your laptop (public internet):
curl -I https://{storage-name}.blob.core.windows.net/       # ✅ Storage
curl -I https://{keyvault-name}.vault.azure.net/           # ✅ Key Vault (requires auth)
curl -I https://{openai-name}.openai.azure.com/            # ✅ OpenAI (requires auth)

# This should NOT work from internet (VNet only):
curl -I https://{cosmos-name}.documents.azure.com/         # ❌ Cosmos DB
```

## 🧪 Testing

### Automated Testing
The test script validates:
- ✅ Resource provisioning and configuration
- ✅ Network security and access controls  
- ✅ RBAC permissions and authentication
- ✅ Service endpoints and private networking
- ✅ Performance baselines and connectivity
- ✅ End-to-end workflow simulation

### Test Report
After running tests, you'll get a detailed report:
```
azure-deployment-test-report-{env}-{timestamp}.txt
```

## 🔧 Customization

### Environment Variables
```bash
# Customize before running scripts
export PROJECT_NAME="my-custom-api"      # Changes resource naming
export LOCATION="westeurope"             # Changes Azure region
export ENVIRONMENT="production"          # Changes environment suffix
```

### Script Modifications
Key areas for customization in the scripts:
- **Resource naming**: Modify naming convention variables
- **Network addressing**: Change CIDR ranges for subnets
- **Security rules**: Adjust NSG rules for your requirements
- **RBAC permissions**: Modify role assignments as needed

## 🚨 Important Security Notes

### Cosmos DB Network Isolation
- **Cosmos DB is configured for VNet access ONLY**
- **Public network access is DISABLED**
- This means it's only accessible from within the Azure VNet or through service endpoints
- Development laptops cannot directly access Cosmos DB over the internet

### Storage Account Public Access
- **Storage Account allows public internet access** as requested
- Blob containers can be accessed from development laptops
- Network security still enforced through authentication and RBAC

### Key Vault Security
- All connection strings and API keys are stored in Key Vault
- RBAC permissions control access to secrets
- Key Vault is accessible from internet but requires proper authentication

## 🔍 Troubleshooting

### Common Issues

#### Permission Errors
```bash
# Ensure you have required RBAC roles
az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv)

# Need: Contributor + User Access Administrator
```

#### Resource Naming Conflicts
```bash
# Storage accounts and Key Vaults need globally unique names
# Scripts include random suffixes to avoid conflicts
# If conflicts occur, re-run the script for new random suffix
```

#### Network Access Issues
```bash
# Check NSG rules
az network nsg rule list --resource-group {rg-name} --nsg-name {nsg-name}

# Verify service endpoints
az network vnet subnet show --resource-group {rg-name} --vnet-name {vnet-name} --name {subnet-name} --query "serviceEndpoints"
```

### Getting Help
1. Check the generated deployment summary file
2. Review the test report for specific failures
3. Consult the detailed documentation files
4. Use Azure Activity Log for detailed error information

## 📖 Documentation Guide

### For Initial Setup
1. Start with **azure-infrastructure-guide.md** for comprehensive overview
2. Use **azure-quick-reference.md** for common commands
3. Follow **production_readiness.md** for application integration

### For Operations
1. Use **azure-quick-reference.md** for daily operations
2. Refer to test reports for validation
3. Check deployment summaries for resource details

### For Troubleshooting
1. Review test failure messages in test reports
2. Use quick reference commands for diagnostics
3. Check Azure Activity Log for detailed errors

## 🎯 Next Steps

After successful infrastructure deployment:

1. **Update Application Code**
   - Replace mock services with real Azure integrations
   - Configure connection strings from Key Vault
   - Enable Application Insights monitoring

2. **Set Up CI/CD Pipeline**
   - Use resource names from deployment summary
   - Configure GitHub Actions with service principal
   - Set up automated deployment to Container Apps

3. **Configure Monitoring**
   - Set up Application Insights dashboards
   - Configure Log Analytics queries
   - Create alerting rules for production monitoring

4. **Security Hardening**
   - Review and audit RBAC assignments
   - Configure Key Vault access policies
   - Set up security monitoring and alerts

## 📞 Support

For issues or questions:
- Review the comprehensive documentation in this folder
- Check Azure Activity Logs for detailed error information
- Consult Azure documentation for service-specific guidance
- Use the test scripts to validate configurations

---

**🚀 You now have enterprise-grade Azure infrastructure ready for production deployment!**
