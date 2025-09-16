#!/bin/bash

# =============================================================================
# Azure Infrastructure Provisioning Script
# Streaming Annotations API - Production Environment
# =============================================================================
#
# This script provisions a complete Azure infrastructure for the Streaming 
# Annotations API including:
# - Virtual Network with subnets for each service
# - Network Security Groups with proper access controls
# - Storage Account (public internet access)
# - Cosmos DB (VNet access only)
# - Azure AI Foundry (OpenAI services)
# - Application Insights & Log Analytics
# - Azure Container Registry
# - Azure Key Vault
# - Proper RBAC assignments for secure access
#
# Prerequisites:
# - Azure CLI installed and logged in: az login
# - Sufficient permissions to create resources and assign RBAC roles
# - Valid Azure subscription
#
# Usage:
#   ./provision-azure-infrastructure.sh [environment] [location]
#
# Example:
#   ./provision-azure-infrastructure.sh prod eastus
#   ./provision-azure-infrastructure.sh staging westus2
#
# =============================================================================

set -euo pipefail  # Exit on error, undefined vars, pipe failures

# =============================================================================
# Configuration & Variables
# =============================================================================

# Default values
ENVIRONMENT="${1:-prod}"
LOCATION="${2:-eastus}"
PROJECT_NAME="streaming-annotations"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)

# Resource naming convention: <project>-<service>-<environment>-<region>
RG_NAME="${PROJECT_NAME}-rg-${ENVIRONMENT}-${LOCATION}"
VNET_NAME="${PROJECT_NAME}-vnet-${ENVIRONMENT}"
NSG_NAME="${PROJECT_NAME}-nsg-${ENVIRONMENT}"
# Storage name must be 3-24 chars, only lowercase letters and numbers
STORAGE_NAME="streamapi${ENVIRONMENT}${RANDOM:0:6}"  # Must be globally unique
COSMOS_NAME="${PROJECT_NAME}-cosmos-${ENVIRONMENT}-${LOCATION}"
AI_HUB_NAME="${PROJECT_NAME}-aihub-${ENVIRONMENT}"
OPENAI_NAME="${PROJECT_NAME}-openai-${ENVIRONMENT}"
APPINSIGHTS_NAME="${PROJECT_NAME}-ai-${ENVIRONMENT}"
LOGANALYTICS_NAME="${PROJECT_NAME}-logs-${ENVIRONMENT}"
# ACR name must be 5-50 chars, only alphanumeric
ACR_NAME="streamapiacr${ENVIRONMENT}${RANDOM:0:6}"  # Must be globally unique
# KeyVault name must be 3-24 chars, letters, numbers, hyphens
KEYVAULT_NAME="streamapi-kv-${ENVIRONMENT}-${RANDOM:0:4}"  # Must be globally unique

# Network configuration
VNET_CIDR="10.0.0.0/16"
SUBNET_STORAGE_CIDR="10.0.1.0/24"
SUBNET_COSMOS_CIDR="10.0.2.0/24"
SUBNET_AI_CIDR="10.0.3.0/24"
SUBNET_ACR_CIDR="10.0.4.0/24"
SUBNET_KEYVAULT_CIDR="10.0.5.0/24"
SUBNET_APPSERVICE_CIDR="10.0.6.0/24"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# =============================================================================
# Helper Functions
# =============================================================================

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if Azure CLI is installed
    if ! command -v az &> /dev/null; then
        log_error "Azure CLI is not installed. Please install it first."
        exit 1
    fi
    
    # Check if logged in to Azure
    if ! az account show &> /dev/null; then
        log_error "Not logged in to Azure. Please run 'az login' first."
        exit 1
    fi
    
    # Get current user info
    CURRENT_USER=$(az account show --query user.name -o tsv)
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    TENANT_ID=$(az account show --query tenantId -o tsv)
    
    log_success "Logged in as: $CURRENT_USER"
    log_success "Subscription ID: $SUBSCRIPTION_ID"
    log_success "Tenant ID: $TENANT_ID"
}

create_resource_group() {
    log_info "Creating resource group: $RG_NAME"
    
    az group create \
        --name "$RG_NAME" \
        --location "$LOCATION" \
        --tags environment="$ENVIRONMENT" project="$PROJECT_NAME" created="$TIMESTAMP"
    
    log_success "Resource group created successfully"
}

create_virtual_network() {
    log_info "Creating virtual network and subnets..."
    
    # Create VNet
    az network vnet create \
        --resource-group "$RG_NAME" \
        --name "$VNET_NAME" \
        --address-prefixes "$VNET_CIDR" \
        --location "$LOCATION"
    
    # Create subnets
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "storage-subnet" \
        --address-prefixes "$SUBNET_STORAGE_CIDR" \
        --service-endpoints "Microsoft.Storage"
    
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "cosmos-subnet" \
        --address-prefixes "$SUBNET_COSMOS_CIDR" \
        --service-endpoints "Microsoft.AzureCosmosDB"
    
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "ai-subnet" \
        --address-prefixes "$SUBNET_AI_CIDR" \
        --service-endpoints "Microsoft.CognitiveServices"
    
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "acr-subnet" \
        --address-prefixes "$SUBNET_ACR_CIDR" \
        --service-endpoints "Microsoft.ContainerRegistry"
    
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "keyvault-subnet" \
        --address-prefixes "$SUBNET_KEYVAULT_CIDR" \
        --service-endpoints "Microsoft.KeyVault"
    
    az network vnet subnet create \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "appservice-subnet" \
        --address-prefixes "$SUBNET_APPSERVICE_CIDR" \
        --delegations "Microsoft.Web/serverFarms"
    
    log_success "Virtual network and subnets created"
}

create_network_security_groups() {
    log_info "Creating Network Security Group..."
    
    # Create NSG
    az network nsg create \
        --resource-group "$RG_NAME" \
        --name "$NSG_NAME" \
        --location "$LOCATION"
    
    # Allow HTTPS traffic from internet
    az network nsg rule create \
        --resource-group "$RG_NAME" \
        --nsg-name "$NSG_NAME" \
        --name "AllowHTTPS" \
        --priority 100 \
        --source-address-prefixes "Internet" \
        --destination-port-ranges 443 \
        --access Allow \
        --protocol Tcp \
        --description "Allow HTTPS from internet"
    
    # Allow HTTP traffic from internet (for development)
    az network nsg rule create \
        --resource-group "$RG_NAME" \
        --nsg-name "$NSG_NAME" \
        --name "AllowHTTP" \
        --priority 110 \
        --source-address-prefixes "Internet" \
        --destination-port-ranges 80 \
        --access Allow \
        --protocol Tcp \
        --description "Allow HTTP from internet"
    
    # Allow internal VNet traffic
    az network nsg rule create \
        --resource-group "$RG_NAME" \
        --nsg-name "$NSG_NAME" \
        --name "AllowVNetTraffic" \
        --priority 200 \
        --source-address-prefixes "VirtualNetwork" \
        --destination-address-prefixes "VirtualNetwork" \
        --destination-port-ranges "*" \
        --access Allow \
        --protocol "*" \
        --description "Allow all traffic within VNet"
    
    # Associate NSG with subnets
    for subnet in "storage-subnet" "cosmos-subnet" "ai-subnet" "acr-subnet" "keyvault-subnet"; do
        az network vnet subnet update \
            --resource-group "$RG_NAME" \
            --vnet-name "$VNET_NAME" \
            --name "$subnet" \
            --network-security-group "$NSG_NAME"
    done
    
    log_success "Network Security Groups created and associated"
}

create_log_analytics() {
    log_info "Creating Log Analytics workspace..."
    
    az monitor log-analytics workspace create \
        --resource-group "$RG_NAME" \
        --workspace-name "$LOGANALYTICS_NAME" \
        --location "$LOCATION" \
        --sku PerGB2018
    
    log_success "Log Analytics workspace created"
}

create_application_insights() {
    log_info "Creating Application Insights..."
    
    # Get Log Analytics workspace ID
    WORKSPACE_ID=$(az monitor log-analytics workspace show \
        --resource-group "$RG_NAME" \
        --workspace-name "$LOGANALYTICS_NAME" \
        --query id -o tsv)
    
    az monitor app-insights component create \
        --app "$APPINSIGHTS_NAME" \
        --location "$LOCATION" \
        --resource-group "$RG_NAME" \
        --workspace "$WORKSPACE_ID" \
        --kind web \
        --application-type web
    
    log_success "Application Insights created"
}

create_storage_account() {
    log_info "Creating Storage Account (with public internet access)..."
    
    az storage account create \
        --name "$STORAGE_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --sku Standard_LRS \
        --kind StorageV2 \
        --access-tier Hot \
        --allow-blob-public-access true \
        --allow-shared-key-access true \
        --public-network-access Enabled \
        --bypass AzureServices \
        --default-action Allow
    
    # Create containers
    az storage container create \
        --name "annotations" \
        --account-name "$STORAGE_NAME" \
        --public-access blob
    
    az storage container create \
        --name "uploads" \
        --account-name "$STORAGE_NAME" \
        --public-access off
    
    # Configure network access (allow from VNet and public internet)
    STORAGE_SUBNET_ID=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "storage-subnet" \
        --query id -o tsv)
    
    az storage account network-rule add \
        --resource-group "$RG_NAME" \
        --account-name "$STORAGE_NAME" \
        --subnet "$STORAGE_SUBNET_ID"
    
    log_success "Storage Account created with public internet access"
}

create_cosmos_db() {
    log_info "Creating Cosmos DB (VNet access only)..."
    
    # Create Cosmos DB account
    az cosmosdb create \
        --name "$COSMOS_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --kind GlobalDocumentDB \
        --default-consistency-level "Session" \
        --enable-automatic-failover false \
        --public-network-access Disabled \
        --enable-virtual-network true
    
    # Create database and container
    az cosmosdb sql database create \
        --account-name "$COSMOS_NAME" \
        --resource-group "$RG_NAME" \
        --name "annotations_db"
    
    az cosmosdb sql container create \
        --account-name "$COSMOS_NAME" \
        --resource-group "$RG_NAME" \
        --database-name "annotations_db" \
        --name "responses" \
        --partition-key-path "/id" \
        --throughput 400
    
    # Configure VNet access
    COSMOS_SUBNET_ID=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "cosmos-subnet" \
        --query id -o tsv)
    
    az cosmosdb network-rule add \
        --resource-group "$RG_NAME" \
        --name "$COSMOS_NAME" \
        --subnet "$COSMOS_SUBNET_ID"
    
    log_success "Cosmos DB created with VNet-only access"
}

create_ai_services() {
    log_info "Creating Azure AI Foundry and OpenAI services..."
    
    # Create AI Hub (AI Foundry)
    az cognitiveservices account create \
        --name "$AI_HUB_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --kind AIServices \
        --sku S0 \
        --public-network-access Enabled \
        --custom-domain "$AI_HUB_NAME"
    
    # Create OpenAI service
    az cognitiveservices account create \
        --name "$OPENAI_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --kind OpenAI \
        --sku S0 \
        --public-network-access Enabled \
        --custom-domain "$OPENAI_NAME"
    
    # Configure VNet access for AI services
    AI_SUBNET_ID=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "ai-subnet" \
        --query id -o tsv)
    
    az cognitiveservices account network-rule add \
        --name "$AI_HUB_NAME" \
        --resource-group "$RG_NAME" \
        --subnet "$AI_SUBNET_ID"
    
    az cognitiveservices account network-rule add \
        --name "$OPENAI_NAME" \
        --resource-group "$RG_NAME" \
        --subnet "$AI_SUBNET_ID"
    
    log_success "Azure AI services created"
}

create_container_registry() {
    log_info "Creating Azure Container Registry..."
    
    az acr create \
        --name "$ACR_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --sku Standard \
        --admin-enabled true \
        --public-network-enabled true
    
    # Configure VNet access
    ACR_SUBNET_ID=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "acr-subnet" \
        --query id -o tsv)
    
    az acr network-rule add \
        --name "$ACR_NAME" \
        --subnet "$ACR_SUBNET_ID"
    
    log_success "Azure Container Registry created"
}

create_key_vault() {
    log_info "Creating Azure Key Vault..."
    
    az keyvault create \
        --name "$KEYVAULT_NAME" \
        --resource-group "$RG_NAME" \
        --location "$LOCATION" \
        --sku standard \
        --enabled-for-disk-encryption true \
        --enabled-for-deployment true \
        --enabled-for-template-deployment true \
        --enable-rbac-authorization true \
        --public-network-access Enabled
    
    # Configure VNet access
    KEYVAULT_SUBNET_ID=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "keyvault-subnet" \
        --query id -o tsv)
    
    az keyvault network-rule add \
        --name "$KEYVAULT_NAME" \
        --subnet "$KEYVAULT_SUBNET_ID"
    
    log_success "Azure Key Vault created"
}

configure_rbac_permissions() {
    log_info "Configuring RBAC permissions..."
    
    # Get current user object ID
    CURRENT_USER_ID=$(az ad signed-in-user show --query id -o tsv)
    
    # Storage Account permissions
    STORAGE_ID=$(az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Storage Blob Data Contributor" \
        --scope "$STORAGE_ID"
    
    # Cosmos DB permissions
    COSMOS_ID=$(az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Cosmos DB Built-in Data Contributor" \
        --scope "$COSMOS_ID"
    
    # AI Services permissions
    AI_HUB_ID=$(az cognitiveservices account show --name "$AI_HUB_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Cognitive Services OpenAI User" \
        --scope "$AI_HUB_ID"
    
    OPENAI_ID=$(az cognitiveservices account show --name "$OPENAI_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Cognitive Services OpenAI User" \
        --scope "$OPENAI_ID"
    
    # Container Registry permissions
    ACR_ID=$(az acr show --name "$ACR_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "AcrPush" \
        --scope "$ACR_ID"
    
    # Key Vault permissions
    KEYVAULT_ID=$(az keyvault show --name "$KEYVAULT_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Key Vault Administrator" \
        --scope "$KEYVAULT_ID"
    
    # Application Insights permissions
    APPINSIGHTS_ID=$(az monitor app-insights component show --app "$APPINSIGHTS_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    az role assignment create \
        --assignee "$CURRENT_USER_ID" \
        --role "Application Insights Component Contributor" \
        --scope "$APPINSIGHTS_ID"
    
    log_success "RBAC permissions configured"
}

store_secrets_in_keyvault() {
    log_info "Storing connection strings and secrets in Key Vault..."
    
    # Storage Account connection string
    STORAGE_CONN_STR=$(az storage account show-connection-string \
        --name "$STORAGE_NAME" \
        --resource-group "$RG_NAME" \
        --query connectionString -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "StorageConnectionString" \
        --value "$STORAGE_CONN_STR"
    
    # Cosmos DB connection string
    COSMOS_CONN_STR=$(az cosmosdb keys list \
        --name "$COSMOS_NAME" \
        --resource-group "$RG_NAME" \
        --type connection-strings \
        --query "connectionStrings[0].connectionString" -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "CosmosConnectionString" \
        --value "$COSMOS_CONN_STR"
    
    # AI Services keys
    AI_KEY=$(az cognitiveservices account keys list \
        --name "$AI_HUB_NAME" \
        --resource-group "$RG_NAME" \
        --query key1 -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "AzureAIKey" \
        --value "$AI_KEY"
    
    OPENAI_KEY=$(az cognitiveservices account keys list \
        --name "$OPENAI_NAME" \
        --resource-group "$RG_NAME" \
        --query key1 -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "OpenAIKey" \
        --value "$OPENAI_KEY"
    
    # Application Insights connection string
    APPINSIGHTS_CONN_STR=$(az monitor app-insights component show \
        --app "$APPINSIGHTS_NAME" \
        --resource-group "$RG_NAME" \
        --query connectionString -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "ApplicationInsightsConnectionString" \
        --value "$APPINSIGHTS_CONN_STR"
    
    # ACR credentials
    ACR_PASSWORD=$(az acr credential show \
        --name "$ACR_NAME" \
        --query passwords[0].value -o tsv)
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "ACRPassword" \
        --value "$ACR_PASSWORD"
    
    log_success "Secrets stored in Key Vault"
}

generate_deployment_summary() {
    log_info "Generating deployment summary..."
    
    cat > "${PROJECT_NAME}-${ENVIRONMENT}-deployment-summary.txt" << EOF
=============================================================================
Azure Infrastructure Deployment Summary
=============================================================================
Environment: $ENVIRONMENT
Location: $LOCATION
Timestamp: $TIMESTAMP
Resource Group: $RG_NAME

=============================================================================
Network Configuration
=============================================================================
Virtual Network: $VNET_NAME ($VNET_CIDR)
Network Security Group: $NSG_NAME

Subnets:
- Storage: $SUBNET_STORAGE_CIDR
- Cosmos DB: $SUBNET_COSMOS_CIDR  
- AI Services: $SUBNET_AI_CIDR
- Container Registry: $SUBNET_ACR_CIDR
- Key Vault: $SUBNET_KEYVAULT_CIDR
- App Service: $SUBNET_APPSERVICE_CIDR

=============================================================================
Deployed Resources
=============================================================================
Storage Account: $STORAGE_NAME (Public Internet Access)
Cosmos DB: $COSMOS_NAME (VNet Access Only)
AI Hub: $AI_HUB_NAME
OpenAI Service: $OPENAI_NAME
Application Insights: $APPINSIGHTS_NAME
Log Analytics: $LOGANALYTICS_NAME
Container Registry: $ACR_NAME
Key Vault: $KEYVAULT_NAME

=============================================================================
Access Configuration
=============================================================================
- Storage Account: Accessible from internet and VNet
- Cosmos DB: Accessible only from VNet (private endpoint)
- AI Services: Accessible from internet and VNet
- Container Registry: Accessible from internet and VNet
- Key Vault: Accessible from internet and VNet
- All resources can communicate within VNet

=============================================================================
RBAC Assignments
=============================================================================
Current user ($CURRENT_USER) has been assigned appropriate roles:
- Storage Blob Data Contributor
- Cosmos DB Built-in Data Contributor
- Cognitive Services OpenAI User
- AcrPush
- Key Vault Administrator
- Application Insights Component Contributor

=============================================================================
Next Steps
=============================================================================
1. Run post-deployment tests: ./test-azure-deployment.sh $ENVIRONMENT
2. Deploy application using infrastructure
3. Configure CI/CD pipeline with resource details
4. Set up monitoring and alerts

=============================================================================
Connection Strings (Stored in Key Vault)
=============================================================================
All connection strings and secrets are stored in Key Vault: $KEYVAULT_NAME

Access them using:
az keyvault secret show --vault-name $KEYVAULT_NAME --name <SecretName>

Available secrets:
- StorageConnectionString
- CosmosConnectionString  
- AzureAIKey
- OpenAIKey
- ApplicationInsightsConnectionString
- ACRPassword

EOF

    log_success "Deployment summary saved to: ${PROJECT_NAME}-${ENVIRONMENT}-deployment-summary.txt"
}

# =============================================================================
# Main Execution
# =============================================================================

main() {
    log_info "Starting Azure infrastructure provisioning..."
    log_info "Environment: $ENVIRONMENT"
    log_info "Location: $LOCATION"
    log_info "Project: $PROJECT_NAME"
    
    check_prerequisites
    
    log_info "Creating infrastructure components..."
    create_resource_group
    create_virtual_network
    create_network_security_groups
    create_log_analytics
    create_application_insights
    create_storage_account
    create_cosmos_db
    create_ai_services
    create_container_registry
    create_key_vault
    configure_rbac_permissions
    store_secrets_in_keyvault
    generate_deployment_summary
    
    log_success "Infrastructure provisioning completed successfully!"
    log_info "Next step: Run './test-azure-deployment.sh $ENVIRONMENT' to verify deployment"
}

# Check if script is being sourced or executed
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
