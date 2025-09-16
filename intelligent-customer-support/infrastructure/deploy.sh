#!/bin/bash

# Azure Infrastructure Deployment Script
# This script deploys the Customer Support System infrastructure using Azure Bicep

set -e  # Exit on any error

# Configuration
SUBSCRIPTION_ID="${AZURE_SUBSCRIPTION_ID}"
RESOURCE_GROUP_PREFIX="rg-customer-support"
LOCATION="eastus"
TEMPLATE_FILE="main.bicep"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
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
    
    # Check if subscription ID is set
    if [ -z "$SUBSCRIPTION_ID" ]; then
        log_warning "AZURE_SUBSCRIPTION_ID environment variable not set."
        SUBSCRIPTION_ID=$(az account show --query id -o tsv)
        log_info "Using current subscription: $SUBSCRIPTION_ID"
    fi
    
    # Set the subscription
    az account set --subscription "$SUBSCRIPTION_ID"
    
    log_success "Prerequisites check completed"
}

create_resource_group() {
    local environment=$1
    local rg_name="${RESOURCE_GROUP_PREFIX}-${environment}"
    
    log_info "Creating resource group: $rg_name"
    
    if az group show --name "$rg_name" &> /dev/null; then
        log_warning "Resource group $rg_name already exists"
    else
        az group create \
            --name "$rg_name" \
            --location "$LOCATION" \
            --tags Environment="$environment" Application="customer-support" ManagedBy="Bicep"
        
        log_success "Resource group $rg_name created"
    fi
    
    echo "$rg_name"
}

validate_template() {
    local environment=$1
    local rg_name=$2
    local param_file="parameters/${environment}.json"
    
    log_info "Validating Bicep template for $environment environment..."
    
    az deployment group validate \
        --resource-group "$rg_name" \
        --template-file "$TEMPLATE_FILE" \
        --parameters "@$param_file" \
        --verbose
    
    log_success "Template validation completed for $environment"
}

deploy_infrastructure() {
    local environment=$1
    local rg_name=$2
    local param_file="parameters/${environment}.json"
    local deployment_name="customer-support-${environment}-$(date +%Y%m%d-%H%M%S)"
    
    log_info "Deploying infrastructure for $environment environment..."
    log_info "Deployment name: $deployment_name"
    
    # Check if parameter file exists
    if [ ! -f "$param_file" ]; then
        log_error "Parameter file $param_file not found"
        exit 1
    fi
    
    # Deploy the template
    az deployment group create \
        --resource-group "$rg_name" \
        --name "$deployment_name" \
        --template-file "$TEMPLATE_FILE" \
        --parameters "@$param_file" \
        --verbose
    
    log_success "Infrastructure deployment completed for $environment"
    
    # Get deployment outputs
    log_info "Retrieving deployment outputs..."
    az deployment group show \
        --resource-group "$rg_name" \
        --name "$deployment_name" \
        --query "properties.outputs" \
        --output table
}

setup_rbac() {
    local environment=$1
    local rg_name=$2
    
    log_info "Setting up RBAC permissions for $environment..."
    
    # Get current user object ID
    USER_OBJECT_ID=$(az ad signed-in-user show --query id -o tsv)
    
    # Get Key Vault name
    KV_NAME=$(az keyvault list --resource-group "$rg_name" --query "[0].name" -o tsv)
    
    if [ -n "$KV_NAME" ]; then
        # Assign Key Vault Secrets Officer role to current user
        az role assignment create \
            --role "Key Vault Secrets Officer" \
            --assignee "$USER_OBJECT_ID" \
            --scope "/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$rg_name/providers/Microsoft.KeyVault/vaults/$KV_NAME"
        
        log_success "RBAC permissions configured for Key Vault: $KV_NAME"
    fi
    
    # Assign Contributor role for Container Apps
    az role assignment create \
        --role "Contributor" \
        --assignee "$USER_OBJECT_ID" \
        --scope "/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$rg_name"
    
    log_success "RBAC permissions configured for resource group: $rg_name"
}

generate_env_file() {
    local environment=$1
    local rg_name=$2
    local env_file=".env.${environment}"
    
    log_info "Generating environment file: $env_file"
    
    # Get resource information
    COSMOS_ACCOUNT=$(az cosmosdb list --resource-group "$rg_name" --query "[0].name" -o tsv)
    STORAGE_ACCOUNT=$(az storage account list --resource-group "$rg_name" --query "[0].name" -o tsv)
    SEARCH_SERVICE=$(az search service list --resource-group "$rg_name" --query "[0].name" -o tsv)
    ACR_NAME=$(az acr list --resource-group "$rg_name" --query "[0].name" -o tsv)
    KV_NAME=$(az keyvault list --resource-group "$rg_name" --query "[0].name" -o tsv)
    APP_INSIGHTS=$(az monitor app-insights component show --resource-group "$rg_name" --query "[0].name" -o tsv 2>/dev/null || echo "")
    
    # Generate .env file
    cat > "$env_file" << EOF
# Azure Environment Configuration for $environment
AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID
AZURE_RESOURCE_GROUP=$rg_name
AZURE_LOCATION=$LOCATION

# Azure Services
COSMOS_ACCOUNT_NAME=$COSMOS_ACCOUNT
COSMOS_ENDPOINT=https://$COSMOS_ACCOUNT.documents.azure.com:443/
COSMOS_DATABASE_NAME=CustomerSupportDB

STORAGE_ACCOUNT_NAME=$STORAGE_ACCOUNT
STORAGE_ACCOUNT_URL=https://$STORAGE_ACCOUNT.blob.core.windows.net

SEARCH_SERVICE_NAME=$SEARCH_SERVICE
SEARCH_ENDPOINT=https://$SEARCH_SERVICE.search.windows.net

ACR_NAME=$ACR_NAME
ACR_LOGIN_SERVER=$ACR_NAME.azurecr.io

KEY_VAULT_NAME=$KV_NAME
KEY_VAULT_URL=https://$KV_NAME.vault.azure.net/

APPLICATION_INSIGHTS_NAME=$APP_INSIGHTS

# Environment
ENVIRONMENT=$environment
EOF

    log_success "Environment file generated: $env_file"
}

show_next_steps() {
    local environment=$1
    
    log_info "Deployment completed! Next steps:"
    echo ""
    echo "1. Update the parameter files with actual values:"
    echo "   - OpenAI API key"
    echo "   - Admin email address"
    echo "   - ACR credentials"
    echo ""
    echo "2. Build and push Docker images:"
    echo "   docker build -t customer-support-api -f docker/api/Dockerfile ."
    echo "   docker build -t customer-support-ui -f docker/ui/Dockerfile ."
    echo ""
    echo "3. Configure secrets in Key Vault"
    echo ""
    echo "4. Test the deployment:"
    echo "   - API: Check health endpoint"
    echo "   - UI: Access the web interface"
    echo ""
    echo "5. Set up monitoring and alerts in Azure Monitor"
    echo ""
}

# Main execution
main() {
    local environment=${1:-"dev"}
    
    log_info "Starting Azure infrastructure deployment for $environment environment"
    
    # Validate environment parameter
    case $environment in
        dev|staging|prod)
            ;;
        *)
            log_error "Invalid environment. Use: dev, staging, or prod"
            exit 1
            ;;
    esac
    
    # Change to infrastructure directory
    cd "$(dirname "$0")"
    
    # Execute deployment steps
    check_prerequisites
    rg_name=$(create_resource_group "$environment")
    validate_template "$environment" "$rg_name"
    deploy_infrastructure "$environment" "$rg_name"
    setup_rbac "$environment" "$rg_name"
    generate_env_file "$environment" "$rg_name"
    show_next_steps "$environment"
    
    log_success "Infrastructure deployment completed successfully!"
}

# Script entry point
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
