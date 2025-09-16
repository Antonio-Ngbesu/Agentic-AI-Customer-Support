# Azure Infrastructure Deployment Script (PowerShell)
# This script deploys the Customer Support System infrastructure using Azure Bicep

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("dev", "staging", "prod")]
    [string]$Environment = "dev",
    
    [Parameter(Mandatory=$false)]
    [string]$SubscriptionId = $env:AZURE_SUBSCRIPTION_ID,
    
    [Parameter(Mandatory=$false)]
    [string]$Location = "eastus",
    
    [Parameter(Mandatory=$false)]
    [switch]$SkipValidation
)

# Configuration
$ResourceGroupPrefix = "rg-customer-support"
$TemplateFile = "main.bicep"

# Functions
function Write-InfoLog {
    param([string]$Message)
    Write-Host "[INFO] $Message" -ForegroundColor Blue
}

function Write-SuccessLog {
    param([string]$Message)
    Write-Host "[SUCCESS] $Message" -ForegroundColor Green
}

function Write-WarningLog {
    param([string]$Message)
    Write-Host "[WARNING] $Message" -ForegroundColor Yellow
}

function Write-ErrorLog {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
}

function Test-Prerequisites {
    Write-InfoLog "Checking prerequisites..."
    
    # Check if Azure CLI is installed
    try {
        $null = az --version
    }
    catch {
        Write-ErrorLog "Azure CLI is not installed. Please install it first."
        exit 1
    }
    
    # Check if logged in to Azure
    try {
        $null = az account show 2>$null
    }
    catch {
        Write-ErrorLog "Not logged in to Azure. Please run 'az login' first."
        exit 1
    }
    
    # Check if subscription ID is set
    if (-not $SubscriptionId) {
        Write-WarningLog "SubscriptionId parameter not provided."
        $SubscriptionId = (az account show --query id -o tsv)
        Write-InfoLog "Using current subscription: $SubscriptionId"
    }
    
    # Set the subscription
    az account set --subscription $SubscriptionId
    
    Write-SuccessLog "Prerequisites check completed"
    return $SubscriptionId
}

function New-ResourceGroup {
    param([string]$Environment)
    
    $rgName = "$ResourceGroupPrefix-$Environment"
    
    Write-InfoLog "Creating resource group: $rgName"
    
    $existingRg = az group show --name $rgName 2>$null
    if ($existingRg) {
        Write-WarningLog "Resource group $rgName already exists"
    }
    else {
        az group create `
            --name $rgName `
            --location $Location `
            --tags Environment=$Environment Application=customer-support ManagedBy=Bicep
        
        Write-SuccessLog "Resource group $rgName created"
    }
    
    return $rgName
}

function Test-BicepTemplate {
    param([string]$Environment, [string]$ResourceGroupName)
    
    $paramFile = "parameters\$Environment.json"
    
    Write-InfoLog "Validating Bicep template for $Environment environment..."
    
    az deployment group validate `
        --resource-group $ResourceGroupName `
        --template-file $TemplateFile `
        --parameters "@$paramFile" `
        --verbose
    
    if ($LASTEXITCODE -ne 0) {
        Write-ErrorLog "Template validation failed for $Environment"
        exit 1
    }
    
    Write-SuccessLog "Template validation completed for $Environment"
}

function Deploy-Infrastructure {
    param([string]$Environment, [string]$ResourceGroupName)
    
    $paramFile = "parameters\$Environment.json"
    $deploymentName = "customer-support-$Environment-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    
    Write-InfoLog "Deploying infrastructure for $Environment environment..."
    Write-InfoLog "Deployment name: $deploymentName"
    
    # Check if parameter file exists
    if (-not (Test-Path $paramFile)) {
        Write-ErrorLog "Parameter file $paramFile not found"
        exit 1
    }
    
    # Deploy the template
    az deployment group create `
        --resource-group $ResourceGroupName `
        --name $deploymentName `
        --template-file $TemplateFile `
        --parameters "@$paramFile" `
        --verbose
    
    if ($LASTEXITCODE -ne 0) {
        Write-ErrorLog "Infrastructure deployment failed for $Environment"
        exit 1
    }
    
    Write-SuccessLog "Infrastructure deployment completed for $Environment"
    
    # Get deployment outputs
    Write-InfoLog "Retrieving deployment outputs..."
    az deployment group show `
        --resource-group $ResourceGroupName `
        --name $deploymentName `
        --query "properties.outputs" `
        --output table
    
    return $deploymentName
}

function Set-RbacPermissions {
    param([string]$Environment, [string]$ResourceGroupName, [string]$SubscriptionId)
    
    Write-InfoLog "Setting up RBAC permissions for $Environment..."
    
    # Get current user object ID
    $userObjectId = az ad signed-in-user show --query id -o tsv
    
    # Get Key Vault name
    $kvName = az keyvault list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    
    if ($kvName) {
        # Assign Key Vault Secrets Officer role to current user
        az role assignment create `
            --role "Key Vault Secrets Officer" `
            --assignee $userObjectId `
            --scope "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroupName/providers/Microsoft.KeyVault/vaults/$kvName"
        
        Write-SuccessLog "RBAC permissions configured for Key Vault: $kvName"
    }
    
    # Assign Contributor role for Container Apps
    az role assignment create `
        --role "Contributor" `
        --assignee $userObjectId `
        --scope "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroupName"
    
    Write-SuccessLog "RBAC permissions configured for resource group: $ResourceGroupName"
}

function New-EnvironmentFile {
    param([string]$Environment, [string]$ResourceGroupName, [string]$SubscriptionId)
    
    $envFile = ".env.$Environment"
    
    Write-InfoLog "Generating environment file: $envFile"
    
    # Get resource information
    $cosmosAccount = az cosmosdb list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    $storageAccount = az storage account list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    $searchService = az search service list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    $acrName = az acr list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    $kvName = az keyvault list --resource-group $ResourceGroupName --query "[0].name" -o tsv
    
    try {
        $appInsights = az monitor app-insights component show --resource-group $ResourceGroupName --query "[0].name" -o tsv 2>$null
    }
    catch {
        $appInsights = ""
    }
    
    # Generate .env file content
    $envContent = @"
# Azure Environment Configuration for $Environment
AZURE_SUBSCRIPTION_ID=$SubscriptionId
AZURE_RESOURCE_GROUP=$ResourceGroupName
AZURE_LOCATION=$Location

# Azure Services
COSMOS_ACCOUNT_NAME=$cosmosAccount
COSMOS_ENDPOINT=https://$cosmosAccount.documents.azure.com:443/
COSMOS_DATABASE_NAME=CustomerSupportDB

STORAGE_ACCOUNT_NAME=$storageAccount
STORAGE_ACCOUNT_URL=https://$storageAccount.blob.core.windows.net

SEARCH_SERVICE_NAME=$searchService
SEARCH_ENDPOINT=https://$searchService.search.windows.net

ACR_NAME=$acrName
ACR_LOGIN_SERVER=$acrName.azurecr.io

KEY_VAULT_NAME=$kvName
KEY_VAULT_URL=https://$kvName.vault.azure.net/

APPLICATION_INSIGHTS_NAME=$appInsights

# Environment
ENVIRONMENT=$Environment
"@

    $envContent | Out-File -FilePath $envFile -Encoding UTF8
    
    Write-SuccessLog "Environment file generated: $envFile"
}

function Show-NextSteps {
    param([string]$Environment)
    
    Write-InfoLog "Deployment completed! Next steps:"
    Write-Host ""
    Write-Host "1. Update the parameter files with actual values:" -ForegroundColor White
    Write-Host "   - OpenAI API key" -ForegroundColor Gray
    Write-Host "   - Admin email address" -ForegroundColor Gray
    Write-Host "   - ACR credentials" -ForegroundColor Gray
    Write-Host ""
    Write-Host "2. Build and push Docker images:" -ForegroundColor White
    Write-Host "   docker build -t customer-support-api -f docker/api/Dockerfile ." -ForegroundColor Gray
    Write-Host "   docker build -t customer-support-ui -f docker/ui/Dockerfile ." -ForegroundColor Gray
    Write-Host ""
    Write-Host "3. Configure secrets in Key Vault" -ForegroundColor White
    Write-Host ""
    Write-Host "4. Test the deployment:" -ForegroundColor White
    Write-Host "   - API: Check health endpoint" -ForegroundColor Gray
    Write-Host "   - UI: Access the web interface" -ForegroundColor Gray
    Write-Host ""
    Write-Host "5. Set up monitoring and alerts in Azure Monitor" -ForegroundColor White
    Write-Host ""
}

# Main execution
function Main {
    Write-InfoLog "Starting Azure infrastructure deployment for $Environment environment"
    
    # Change to infrastructure directory
    $scriptPath = $PSScriptRoot
    if ($scriptPath) {
        Set-Location $scriptPath
    }
    
    try {
        # Execute deployment steps
        $subscriptionId = Test-Prerequisites
        $rgName = New-ResourceGroup -Environment $Environment
        
        if (-not $SkipValidation) {
            Test-BicepTemplate -Environment $Environment -ResourceGroupName $rgName
        }
        
        $deploymentName = Deploy-Infrastructure -Environment $Environment -ResourceGroupName $rgName
        Set-RbacPermissions -Environment $Environment -ResourceGroupName $rgName -SubscriptionId $subscriptionId
        New-EnvironmentFile -Environment $Environment -ResourceGroupName $rgName -SubscriptionId $subscriptionId
        Show-NextSteps -Environment $Environment
        
        Write-SuccessLog "Infrastructure deployment completed successfully!"
    }
    catch {
        Write-ErrorLog "Deployment failed: $($_.Exception.Message)"
        exit 1
    }
}

# Script entry point
if ($MyInvocation.InvocationName -ne '.') {
    Main
}
