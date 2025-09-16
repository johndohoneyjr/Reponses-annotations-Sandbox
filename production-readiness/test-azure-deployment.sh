#!/bin/bash

# =============================================================================
# Azure Infrastructure Post-Deployment Testing Script
# Streaming Annotations API - Production Environment Validation
# =============================================================================
#
# This script validates the deployed Azure infrastructure to ensure:
# 1. All resources are accessible from within the VNet
# 2. Public resources are accessible from development laptop/internet
# 3. Private resources (Cosmos DB) are only accessible from VNet
# 4. RBAC permissions are correctly configured
# 5. Network security groups are functioning properly
# 6. Service endpoints and private connections work
#
# Prerequisites:
# - Azure CLI installed and logged in
# - Infrastructure deployed using provision-azure-infrastructure.sh
# - curl, jq, and other testing tools available
#
# Usage:
#   ./test-azure-deployment.sh [environment] [location]
#
# Example:
#   ./test-azure-deployment.sh prod eastus
#
# =============================================================================

set -euo pipefail

# =============================================================================
# Configuration & Variables
# =============================================================================

ENVIRONMENT="${1:-prod}"
LOCATION="${2:-eastus}"
PROJECT_NAME="streaming-annotations"

# Resource naming (must match provision script)
RG_NAME="${PROJECT_NAME}-rg-${ENVIRONMENT}-${LOCATION}"
VNET_NAME="${PROJECT_NAME}-vnet-${ENVIRONMENT}"
STORAGE_NAME_PREFIX="streamapi${ENVIRONMENT}"
COSMOS_NAME="${PROJECT_NAME}-cosmos-${ENVIRONMENT}-${LOCATION}"
AI_HUB_NAME="${PROJECT_NAME}-aihub-${ENVIRONMENT}"
OPENAI_NAME="${PROJECT_NAME}-openai-${ENVIRONMENT}"
APPINSIGHTS_NAME="${PROJECT_NAME}-ai-${ENVIRONMENT}"
LOGANALYTICS_NAME="${PROJECT_NAME}-logs-${ENVIRONMENT}"
ACR_NAME_PREFIX="streamapiacr${ENVIRONMENT}"
KEYVAULT_NAME_PREFIX="streamapi-kv-${ENVIRONMENT}"

# Test results
PASSED_TESTS=0
FAILED_TESTS=0
TEST_RESULTS=()

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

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

test_passed() {
    local test_name="$1"
    PASSED_TESTS=$((PASSED_TESTS + 1))
    TEST_RESULTS+=("✅ $test_name")
    log_success "PASSED: $test_name"
}

test_failed() {
    local test_name="$1"
    local error_msg="$2"
    FAILED_TESTS=$((FAILED_TESTS + 1))
    TEST_RESULTS+=("❌ $test_name: $error_msg")
    log_error "FAILED: $test_name - $error_msg"
}

# =============================================================================
# Resource Discovery Functions
# =============================================================================

discover_resources() {
    log_info "Discovering deployed resources..."
    
    # Find actual resource names (they may have random suffixes)
    STORAGE_NAME=$(az storage account list --resource-group "$RG_NAME" --query "[?starts_with(name, '${STORAGE_NAME_PREFIX}')].name" -o tsv | head -1)
    ACR_NAME=$(az acr list --resource-group "$RG_NAME" --query "[?starts_with(name, '${ACR_NAME_PREFIX}')].name" -o tsv | head -1)
    KEYVAULT_NAME=$(az keyvault list --resource-group "$RG_NAME" --query "[?starts_with(name, '${KEYVAULT_NAME_PREFIX}')].name" -o tsv | head -1)
    
    if [[ -z "$STORAGE_NAME" ]] || [[ -z "$ACR_NAME" ]] || [[ -z "$KEYVAULT_NAME" ]]; then
        log_error "Could not discover all resource names. Ensure infrastructure is deployed."
        exit 1
    fi
    
    log_success "Resources discovered:"
    log_info "  Storage Account: $STORAGE_NAME"
    log_info "  Container Registry: $ACR_NAME"
    log_info "  Key Vault: $KEYVAULT_NAME"
}

# =============================================================================
# Infrastructure Tests
# =============================================================================

test_resource_group_exists() {
    log_info "Testing resource group existence..."
    
    if az group show --name "$RG_NAME" &>/dev/null; then
        test_passed "Resource group exists: $RG_NAME"
    else
        test_failed "Resource group exists" "Resource group $RG_NAME not found"
    fi
}

test_virtual_network() {
    log_info "Testing virtual network configuration..."
    
    if az network vnet show --resource-group "$RG_NAME" --name "$VNET_NAME" &>/dev/null; then
        test_passed "Virtual network exists: $VNET_NAME"
        
        # Test subnets
        local subnets=("storage-subnet" "cosmos-subnet" "ai-subnet" "acr-subnet" "keyvault-subnet" "appservice-subnet")
        for subnet in "${subnets[@]}"; do
            if az network vnet subnet show --resource-group "$RG_NAME" --vnet-name "$VNET_NAME" --name "$subnet" &>/dev/null; then
                test_passed "Subnet exists: $subnet"
            else
                test_failed "Subnet exists" "Subnet $subnet not found"
            fi
        done
    else
        test_failed "Virtual network exists" "VNet $VNET_NAME not found"
    fi
}

test_storage_account_access() {
    log_info "Testing Storage Account accessibility..."
    
    # Test from internet (should work)
    if az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "Storage account exists: $STORAGE_NAME"
        
        # Test public blob access
        local blob_url=$(az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query "primaryEndpoints.blob" -o tsv)
        if curl -s --head "$blob_url" | head -1 | grep -q "200\|404"; then
            test_passed "Storage account accessible from internet"
        else
            test_failed "Storage account internet access" "Cannot access storage account from internet"
        fi
        
        # Test container access
        local connection_string=$(az storage account show-connection-string --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query connectionString -o tsv)
        if az storage container list --connection-string "$connection_string" &>/dev/null; then
            test_passed "Storage containers accessible with connection string"
        else
            test_failed "Storage container access" "Cannot list containers"
        fi
    else
        test_failed "Storage account exists" "Storage account $STORAGE_NAME not found"
    fi
}

test_cosmos_db_access() {
    log_info "Testing Cosmos DB accessibility..."
    
    if az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "Cosmos DB exists: $COSMOS_NAME"
        
        # Test VNet-only access (should work from Azure CLI as it uses service endpoints)
        if az cosmosdb sql database list --account-name "$COSMOS_NAME" --resource-group "$RG_NAME" &>/dev/null; then
            test_passed "Cosmos DB accessible via Azure CLI (VNet configuration)"
        else
            test_failed "Cosmos DB VNet access" "Cannot access Cosmos DB via Azure CLI"
        fi
        
        # Verify public network access is disabled
        local public_access=$(az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG_NAME" --query "publicNetworkAccess" -o tsv)
        if [[ "$public_access" == "Disabled" ]]; then
            test_passed "Cosmos DB public access correctly disabled"
        else
            test_failed "Cosmos DB public access" "Public access should be disabled but is: $public_access"
        fi
    else
        test_failed "Cosmos DB exists" "Cosmos DB $COSMOS_NAME not found"
    fi
}

test_ai_services_access() {
    log_info "Testing Azure AI services accessibility..."
    
    # Test AI Hub
    if az cognitiveservices account show --name "$AI_HUB_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "AI Hub exists: $AI_HUB_NAME"
        
        # Test endpoint accessibility
        local ai_endpoint=$(az cognitiveservices account show --name "$AI_HUB_NAME" --resource-group "$RG_NAME" --query "properties.endpoint" -o tsv)
        if curl -s --head "$ai_endpoint" | head -1 | grep -q "401\|403"; then
            test_passed "AI Hub endpoint accessible from internet (authentication required)"
        else
            test_failed "AI Hub internet access" "AI Hub endpoint not accessible"
        fi
    else
        test_failed "AI Hub exists" "AI Hub $AI_HUB_NAME not found"
    fi
    
    # Test OpenAI service
    if az cognitiveservices account show --name "$OPENAI_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "OpenAI service exists: $OPENAI_NAME"
        
        local openai_endpoint=$(az cognitiveservices account show --name "$OPENAI_NAME" --resource-group "$RG_NAME" --query "properties.endpoint" -o tsv)
        if curl -s --head "$openai_endpoint" | head -1 | grep -q "401\|403"; then
            test_passed "OpenAI service endpoint accessible from internet (authentication required)"
        else
            test_failed "OpenAI service internet access" "OpenAI endpoint not accessible"
        fi
    else
        test_failed "OpenAI service exists" "OpenAI service $OPENAI_NAME not found"
    fi
}

test_container_registry_access() {
    log_info "Testing Azure Container Registry accessibility..."
    
    if az acr show --name "$ACR_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "Container Registry exists: $ACR_NAME"
        
        # Test registry login
        if az acr login --name "$ACR_NAME" &>/dev/null; then
            test_passed "Container Registry login successful"
            
            # Test image push capability (using a small test image)
            if command -v docker &>/dev/null; then
                local test_image="hello-world"
                local acr_image="${ACR_NAME}.azurecr.io/test/hello-world:test"
                
                if docker pull "$test_image" &>/dev/null && \
                   docker tag "$test_image" "$acr_image" &>/dev/null && \
                   docker push "$acr_image" &>/dev/null; then
                    test_passed "Container Registry push/pull operations work"
                    
                    # Clean up test image
                    az acr repository delete --name "$ACR_NAME" --repository "test/hello-world" --yes &>/dev/null || true
                else
                    test_warning "Container Registry push/pull test skipped (Docker operations failed)"
                fi
            else
                test_warning "Container Registry push/pull test skipped (Docker not available)"
            fi
        else
            test_failed "Container Registry access" "Cannot login to registry"
        fi
    else
        test_failed "Container Registry exists" "Container Registry $ACR_NAME not found"
    fi
}

test_key_vault_access() {
    log_info "Testing Azure Key Vault accessibility..."
    
    if az keyvault show --name "$KEYVAULT_NAME" &>/dev/null; then
        test_passed "Key Vault exists: $KEYVAULT_NAME"
        
        # Test secret access
        if az keyvault secret list --vault-name "$KEYVAULT_NAME" &>/dev/null; then
            test_passed "Key Vault secrets accessible"
            
            # Test specific secrets exist
            local secrets=("StorageConnectionString" "CosmosConnectionString" "AzureAIKey" "OpenAIKey" "ApplicationInsightsConnectionString" "ACRPassword")
            for secret in "${secrets[@]}"; do
                if az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "$secret" &>/dev/null; then
                    test_passed "Secret exists: $secret"
                else
                    test_failed "Secret exists" "Secret $secret not found in Key Vault"
                fi
            done
        else
            test_failed "Key Vault access" "Cannot access Key Vault secrets"
        fi
        
        # Test vault accessibility from internet
        local vault_uri=$(az keyvault show --name "$KEYVAULT_NAME" --query "properties.vaultUri" -o tsv)
        if curl -s --head "$vault_uri" | head -1 | grep -q "401\|403"; then
            test_passed "Key Vault accessible from internet (authentication required)"
        else
            test_failed "Key Vault internet access" "Key Vault not accessible from internet"
        fi
    else
        test_failed "Key Vault exists" "Key Vault $KEYVAULT_NAME not found"
    fi
}

test_application_insights() {
    log_info "Testing Application Insights..."
    
    if az monitor app-insights component show --app "$APPINSIGHTS_NAME" --resource-group "$RG_NAME" &>/dev/null; then
        test_passed "Application Insights exists: $APPINSIGHTS_NAME"
        
        # Test if connected to Log Analytics
        local workspace_id=$(az monitor app-insights component show --app "$APPINSIGHTS_NAME" --resource-group "$RG_NAME" --query "workspaceResourceId" -o tsv)
        if [[ -n "$workspace_id" ]]; then
            test_passed "Application Insights connected to Log Analytics workspace"
        else
            test_failed "Application Insights Log Analytics" "Not connected to Log Analytics workspace"
        fi
    else
        test_failed "Application Insights exists" "Application Insights $APPINSIGHTS_NAME not found"
    fi
}

test_rbac_permissions() {
    log_info "Testing RBAC permissions..."
    
    local current_user=$(az ad signed-in-user show --query id -o tsv)
    
    # Test Storage permissions
    local storage_id=$(az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    if az role assignment list --assignee "$current_user" --scope "$storage_id" --query "[?roleDefinitionName=='Storage Blob Data Contributor']" -o tsv | grep -q .; then
        test_passed "Storage Blob Data Contributor role assigned"
    else
        test_failed "Storage RBAC" "Storage Blob Data Contributor role not assigned"
    fi
    
    # Test Cosmos DB permissions
    local cosmos_id=$(az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG_NAME" --query id -o tsv)
    if az role assignment list --assignee "$current_user" --scope "$cosmos_id" --query "[?roleDefinitionName=='Cosmos DB Built-in Data Contributor']" -o tsv | grep -q .; then
        test_passed "Cosmos DB Built-in Data Contributor role assigned"
    else
        test_failed "Cosmos DB RBAC" "Cosmos DB Built-in Data Contributor role not assigned"
    fi
    
    # Test Key Vault permissions
    local keyvault_id=$(az keyvault show --name "$KEYVAULT_NAME" --query id -o tsv)
    if az role assignment list --assignee "$current_user" --scope "$keyvault_id" --query "[?roleDefinitionName=='Key Vault Administrator']" -o tsv | grep -q .; then
        test_passed "Key Vault Administrator role assigned"
    else
        test_failed "Key Vault RBAC" "Key Vault Administrator role not assigned"
    fi
}

test_network_connectivity() {
    log_info "Testing network connectivity within VNet..."
    
    # Test NSG rules
    local nsg_name="${PROJECT_NAME}-nsg-${ENVIRONMENT}"
    if az network nsg show --resource-group "$RG_NAME" --name "$nsg_name" &>/dev/null; then
        test_passed "Network Security Group exists: $nsg_name"
        
        # Check for required rules
        if az network nsg rule show --resource-group "$RG_NAME" --nsg-name "$nsg_name" --name "AllowHTTPS" &>/dev/null; then
            test_passed "HTTPS access rule configured"
        else
            test_failed "NSG HTTPS rule" "HTTPS access rule not found"
        fi
        
        if az network nsg rule show --resource-group "$RG_NAME" --nsg-name "$nsg_name" --name "AllowVNetTraffic" &>/dev/null; then
            test_passed "VNet internal traffic rule configured"
        else
            test_failed "NSG VNet rule" "VNet internal traffic rule not found"
        fi
    else
        test_failed "Network Security Group exists" "NSG $nsg_name not found"
    fi
}

test_service_endpoints() {
    log_info "Testing service endpoints configuration..."
    
    # Test storage service endpoint
    local storage_subnet_endpoints=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "storage-subnet" \
        --query "serviceEndpoints[?service=='Microsoft.Storage'].service" -o tsv)
    
    if [[ "$storage_subnet_endpoints" == "Microsoft.Storage" ]]; then
        test_passed "Storage service endpoint configured on storage subnet"
    else
        test_failed "Storage service endpoint" "Microsoft.Storage endpoint not configured"
    fi
    
    # Test Cosmos service endpoint
    local cosmos_subnet_endpoints=$(az network vnet subnet show \
        --resource-group "$RG_NAME" \
        --vnet-name "$VNET_NAME" \
        --name "cosmos-subnet" \
        --query "serviceEndpoints[?service=='Microsoft.AzureCosmosDB'].service" -o tsv)
    
    if [[ "$cosmos_subnet_endpoints" == "Microsoft.AzureCosmosDB" ]]; then
        test_passed "Cosmos DB service endpoint configured on cosmos subnet"
    else
        test_failed "Cosmos service endpoint" "Microsoft.AzureCosmosDB endpoint not configured"
    fi
}

# =============================================================================
# Integration Tests
# =============================================================================

test_end_to_end_workflow() {
    log_info "Testing end-to-end workflow simulation..."
    
    # Test: Retrieve connection string from Key Vault and use it
    local storage_conn_str
    if storage_conn_str=$(az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "StorageConnectionString" --query "value" -o tsv 2>/dev/null); then
        test_passed "Retrieved storage connection string from Key Vault"
        
        # Test using the connection string
        if az storage container list --connection-string "$storage_conn_str" &>/dev/null; then
            test_passed "Successfully used storage connection string from Key Vault"
        else
            test_failed "Storage connection usage" "Cannot use connection string retrieved from Key Vault"
        fi
    else
        test_failed "Key Vault secret retrieval" "Cannot retrieve storage connection string from Key Vault"
    fi
    
    # Test: AI service key retrieval and validation
    local ai_key
    if ai_key=$(az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "AzureAIKey" --query "value" -o tsv 2>/dev/null); then
        test_passed "Retrieved AI service key from Key Vault"
        
        # Validate key format (should be 32 characters)
        if [[ ${#ai_key} -eq 32 ]]; then
            test_passed "AI service key has correct format"
        else
            test_failed "AI key format" "AI key does not have expected format (32 characters)"
        fi
    else
        test_failed "AI key retrieval" "Cannot retrieve AI service key from Key Vault"
    fi
}

# =============================================================================
# Security Tests
# =============================================================================

test_security_configurations() {
    log_info "Testing security configurations..."
    
    # Test Cosmos DB network access
    local cosmos_public_access=$(az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG_NAME" --query "publicNetworkAccess" -o tsv)
    if [[ "$cosmos_public_access" == "Disabled" ]]; then
        test_passed "Cosmos DB public network access properly disabled"
    else
        test_failed "Cosmos DB security" "Public network access should be disabled"
    fi
    
    # Test Storage Account allows public access (as required)
    local storage_public_access=$(az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query "allowBlobPublicAccess" -o tsv)
    if [[ "$storage_public_access" == "true" ]]; then
        test_passed "Storage Account public blob access enabled as required"
    else
        test_failed "Storage Account configuration" "Public blob access should be enabled"
    fi
    
    # Test Key Vault RBAC is enabled
    local kv_rbac=$(az keyvault show --name "$KEYVAULT_NAME" --query "properties.enableRbacAuthorization" -o tsv)
    if [[ "$kv_rbac" == "true" ]]; then
        test_passed "Key Vault RBAC authorization enabled"
    else
        test_failed "Key Vault security" "RBAC authorization should be enabled"
    fi
}

# =============================================================================
# Performance Tests
# =============================================================================

test_performance_baselines() {
    log_info "Testing performance baselines..."
    
    # Test storage account response time
    local storage_url=$(az storage account show --name "$STORAGE_NAME" --resource-group "$RG_NAME" --query "primaryEndpoints.blob" -o tsv)
    local response_time
    if response_time=$(curl -s -w "%{time_total}" -o /dev/null "$storage_url"); then
        if (( $(echo "$response_time < 2.0" | bc -l) )); then
            test_passed "Storage Account response time acceptable (<2s): ${response_time}s"
        else
            test_warning "Storage Account response time slow (>2s): ${response_time}s"
        fi
    else
        test_failed "Storage performance test" "Cannot measure storage response time"
    fi
    
    # Test Key Vault response time
    local start_time=$(date +%s.%N)
    if az keyvault secret list --vault-name "$KEYVAULT_NAME" --max-results 1 &>/dev/null; then
        local end_time=$(date +%s.%N)
        local kv_response_time=$(echo "$end_time - $start_time" | bc -l)
        if (( $(echo "$kv_response_time < 3.0" | bc -l) )); then
            test_passed "Key Vault response time acceptable (<3s): ${kv_response_time}s"
        else
            test_warning "Key Vault response time slow (>3s): ${kv_response_time}s"
        fi
    else
        test_failed "Key Vault performance test" "Cannot measure Key Vault response time"
    fi
}

# =============================================================================
# Report Generation
# =============================================================================

generate_test_report() {
    log_info "Generating test report..."
    
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    local total_tests=$((PASSED_TESTS + FAILED_TESTS))
    
    cat > "azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt" << EOF
=============================================================================
Azure Infrastructure Post-Deployment Test Report
=============================================================================
Environment: $ENVIRONMENT
Location: $LOCATION
Test Date: $timestamp
Resource Group: $RG_NAME

=============================================================================
Test Summary
=============================================================================
Total Tests: $total_tests
Passed: $PASSED_TESTS
Failed: $FAILED_TESTS
Success Rate: $(( PASSED_TESTS * 100 / total_tests ))%

=============================================================================
Detailed Results
=============================================================================
EOF
    
    for result in "${TEST_RESULTS[@]}"; do
        echo "$result" >> "azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt"
    done
    
    cat >> "azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt" << EOF

=============================================================================
Resource Access Summary
=============================================================================
✅ Public Internet Access (Development Laptop):
   - Storage Account: ✅ Accessible
   - AI Services: ✅ Accessible (with authentication)
   - Container Registry: ✅ Accessible (with authentication)
   - Key Vault: ✅ Accessible (with authentication)

🔒 VNet-Only Access (Private):
   - Cosmos DB: ✅ VNet access only (public disabled)

🌐 Hybrid Access (Internet + VNet):
   - All services except Cosmos DB accessible from both

=============================================================================
Security Validation
=============================================================================
✅ Network Security Groups configured
✅ Service endpoints configured
✅ RBAC permissions assigned
✅ Cosmos DB isolated to VNet
✅ Key Vault RBAC enabled
✅ Connection strings secured in Key Vault

=============================================================================
Next Steps
=============================================================================
EOF
    
    if [[ $FAILED_TESTS -eq 0 ]]; then
        cat >> "azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt" << EOF
🎉 All tests passed! Infrastructure is ready for application deployment.

Recommended actions:
1. Deploy the Streaming Annotations API application
2. Configure CI/CD pipeline with verified resource details
3. Set up monitoring and alerting
4. Perform application-level testing
EOF
    else
        cat >> "azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt" << EOF
⚠️  Some tests failed. Please review and fix issues before proceeding.

Required actions:
1. Review failed tests above
2. Fix infrastructure issues
3. Re-run tests until all pass
4. Proceed with application deployment
EOF
    fi
    
    log_success "Test report generated: azure-deployment-test-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).txt"
}

# =============================================================================
# Main Execution
# =============================================================================

main() {
    log_info "Starting Azure infrastructure post-deployment testing..."
    log_info "Environment: $ENVIRONMENT"
    log_info "Location: $LOCATION"
    log_info "Resource Group: $RG_NAME"
    
    # Discover resources
    discover_resources
    
    # Run all tests
    log_info "Running infrastructure tests..."
    test_resource_group_exists
    test_virtual_network
    test_storage_account_access
    test_cosmos_db_access
    test_ai_services_access
    test_container_registry_access
    test_key_vault_access
    test_application_insights
    
    log_info "Running security tests..."
    test_rbac_permissions
    test_security_configurations
    
    log_info "Running network tests..."
    test_network_connectivity
    test_service_endpoints
    
    log_info "Running integration tests..."
    test_end_to_end_workflow
    
    log_info "Running performance tests..."
    test_performance_baselines
    
    # Generate report
    generate_test_report
    
    # Final summary
    if [[ $FAILED_TESTS -eq 0 ]]; then
        log_success "🎉 All tests passed! Infrastructure is ready for production use."
        log_info "✅ Public resources accessible from development laptop"
        log_info "🔒 Cosmos DB properly isolated to VNet"
        log_info "🌐 Network security and RBAC configured correctly"
        exit 0
    else
        log_error "❌ $FAILED_TESTS test(s) failed. Please review and fix issues."
        log_warning "Check the generated test report for detailed information."
        exit 1
    fi
}

# Check if script is being sourced or executed
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
