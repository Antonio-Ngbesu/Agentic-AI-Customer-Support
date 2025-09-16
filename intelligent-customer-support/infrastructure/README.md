# Infrastructure as Code for Customer Support System

This directory contains Azure Bicep templates and deployment scripts for the Intelligent Customer Support Agent System.

## 📁 Directory Structure

```
infrastructure/
├── main.bicep              # Main Bicep template
├── parameters/             # Environment-specific parameters
│   ├── dev.json           # Development environment
│   ├── staging.json       # Staging environment
│   └── prod.json          # Production environment
├── deploy.sh              # Bash deployment script
├── deploy.ps1             # PowerShell deployment script
└── README.md              # This file
```

## 🏗️ Infrastructure Components

### Core Services

- **Azure Container Registry (ACR)**: Stores Docker images
- **Azure Key Vault**: Manages secrets and configuration
- **Azure Cosmos DB**: NoSQL database for conversations and messages
- **Azure Storage Account**: Blob storage for knowledge base documents
- **Azure AI Search**: Semantic search and retrieval capabilities
- **Azure Container Apps**: Serverless containers for API and UI
- **Application Insights**: Monitoring and telemetry
- **Log Analytics Workspace**: Centralized logging

### Networking & Security

- **Managed Identity**: Secure service-to-service authentication
- **RBAC**: Role-based access control
- **Private Endpoints**: Secure service connectivity (production)
- **Network Security Groups**: Traffic filtering

### Monitoring & Alerting

- **Azure Monitor**: Metrics and alerts
- **Action Groups**: Notification channels
- **Alert Rules**: High latency and error rate monitoring

## 🚀 Deployment

### Prerequisites

1. **Azure CLI**: Install from [azure.microsoft.com](https://docs.microsoft.com/cli/azure/install-azure-cli)
2. **Azure Subscription**: Active subscription with appropriate permissions
3. **Login**: `az login` to authenticate

### Quick Start

#### Using Bash (Linux/macOS/WSL)

```bash
# Make script executable
chmod +x deploy.sh

# Deploy to development environment
./deploy.sh dev

# Deploy to staging environment
./deploy.sh staging

# Deploy to production environment
./deploy.sh prod
```

#### Using PowerShell (Windows)

```powershell
# Deploy to development environment
.\deploy.ps1 -Environment dev

# Deploy to staging environment
.\deploy.ps1 -Environment staging

# Deploy to production environment
.\deploy.ps1 -Environment prod

# Skip validation (faster deployment)
.\deploy.ps1 -Environment dev -SkipValidation
```

### Manual Deployment

```bash
# 1. Create resource group
az group create \
  --name rg-customer-support-dev \
  --location eastus

# 2. Validate template
az deployment group validate \
  --resource-group rg-customer-support-dev \
  --template-file main.bicep \
  --parameters @parameters/dev.json

# 3. Deploy infrastructure
az deployment group create \
  --resource-group rg-customer-support-dev \
  --name customer-support-dev \
  --template-file main.bicep \
  --parameters @parameters/dev.json
```

## ⚙️ Configuration

### Environment Parameters

Update the parameter files in `parameters/` directory with your specific values:

#### Required Parameters

| Parameter          | Description                    | Example                        |
| ------------------ | ------------------------------ | ------------------------------ |
| `location`         | Azure region                   | `"East US"`                    |
| `environment`      | Environment name               | `"dev"`, `"staging"`, `"prod"` |
| `appName`          | Application name prefix        | `"customer-support"`           |
| `adminEmail`       | Administrator email for alerts | `"admin@company.com"`          |
| `openaiApiKey`     | OpenAI API key                 | `"sk-..."`                     |
| `acrAdminUsername` | ACR admin username             | `"customersupportdevacr"`      |
| `acrAdminPassword` | ACR admin password             | `"password123"`                |

#### Development Example

```json
{
  "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
  "contentVersion": "1.0.0.0",
  "parameters": {
    "location": {
      "value": "East US"
    },
    "environment": {
      "value": "dev"
    },
    "appName": {
      "value": "customer-support"
    },
    "adminEmail": {
      "value": "your-email@company.com"
    },
    "openaiApiKey": {
      "value": "your-openai-api-key"
    },
    "acrAdminUsername": {
      "value": "customersupportdevacr"
    },
    "acrAdminPassword": {
      "value": "your-secure-password"
    }
  }
}
```

## 🔐 Security Configuration

### Key Vault Secrets

The deployment automatically creates secrets in Azure Key Vault:

- `openai-api-key`: OpenAI API key for AI models
- `acr-username`: Container registry username
- `acr-password`: Container registry password

### RBAC Assignments

The deployment script configures the following role assignments:

- **Key Vault Secrets Officer**: Access to manage secrets
- **Contributor**: Access to manage Container Apps and resources

### Managed Identity

Container Apps use system-assigned managed identities for secure access to:

- Azure Key Vault (secrets access)
- Azure Cosmos DB (data operations)
- Azure Storage (blob operations)
- Azure AI Search (indexing and search)

## 📊 Monitoring

### Built-in Alerts

The infrastructure includes pre-configured alerts:

#### High Latency Alert

- **Metric**: Request Duration
- **Threshold**: > 5 seconds
- **Frequency**: Every 1 minute
- **Window**: 5 minutes

#### High Error Rate Alert

- **Metric**: Requests Per Second
- **Threshold**: > 10 errors/second
- **Frequency**: Every 1 minute
- **Window**: 5 minutes

### Application Insights

Monitors:

- Request telemetry
- Dependency calls
- Exception tracking
- Performance counters
- Custom metrics

### Log Analytics

Centralized logging for:

- Container Apps logs
- Azure service logs
- Application telemetry
- Security audit logs

## 🌍 Environment-Specific Configurations

### Development

- **Scale**: Minimal resources (1 replica, basic SKUs)
- **Security**: Relaxed network rules
- **Monitoring**: Basic alerts
- **Cost**: Optimized for development

### Staging

- **Scale**: Production-like sizing
- **Security**: Production security policies
- **Monitoring**: Full monitoring suite
- **Cost**: Balanced performance and cost

### Production

- **Scale**: High availability (multiple replicas)
- **Security**: Maximum security hardening
- **Monitoring**: Comprehensive alerting
- **Cost**: Performance optimized

## 🔧 Post-Deployment Steps

### 1. Configure Secrets

```bash
# Set OpenAI API key
az keyvault secret set \
  --vault-name customer-support-dev-kv \
  --name openai-api-key \
  --value "your-openai-api-key"
```

### 2. Build and Push Images

```bash
# Build API image
docker build -t customer-support-api -f docker/api/Dockerfile .

# Build UI image
docker build -t customer-support-ui -f docker/ui/Dockerfile .

# Tag and push to ACR
az acr login --name customersupportdevacr
docker tag customer-support-api customersupportdevacr.azurecr.io/customer-support-api:latest
docker tag customer-support-ui customersupportdevacr.azurecr.io/customer-support-ui:latest
docker push customersupportdevacr.azurecr.io/customer-support-api:latest
docker push customersupportdevacr.azurecr.io/customer-support-ui:latest
```

### 3. Verify Deployment

```bash
# Check API health
curl https://customer-support-dev-api.app/health

# Check UI accessibility
curl https://customer-support-dev-ui.app
```

### 4. Load Knowledge Base

```bash
# Upload sample documents
az storage blob upload-batch \
  --destination knowledge-base \
  --source ./sample-docs \
  --account-name customersupportdevstorage
```

## 🛠️ Troubleshooting

### Common Issues

#### 1. Resource Name Conflicts

**Problem**: Resource names must be globally unique
**Solution**: Update `appName` parameter or add random suffix

#### 2. Permission Errors

**Problem**: Insufficient permissions for deployment
**Solution**: Ensure you have `Contributor` role on subscription

#### 3. Template Validation Errors

**Problem**: Bicep template validation fails
**Solution**: Check parameter values and Azure resource availability

#### 4. Container App Deployment Fails

**Problem**: Images not found in registry
**Solution**: Build and push Docker images before deployment

### Debugging Commands

```bash
# Check deployment status
az deployment group show \
  --resource-group rg-customer-support-dev \
  --name customer-support-dev

# View deployment logs
az deployment group list \
  --resource-group rg-customer-support-dev

# Check container app logs
az containerapp logs show \
  --name customer-support-dev-api \
  --resource-group rg-customer-support-dev
```

## 🔄 Updates and Maintenance

### Updating Infrastructure

```bash
# Update template and redeploy
./deploy.sh dev

# Or deploy specific changes
az deployment group create \
  --resource-group rg-customer-support-dev \
  --template-file main.bicep \
  --parameters @parameters/dev.json \
  --mode Incremental
```

### Backup and Recovery

- **Cosmos DB**: Automatic backups enabled
- **Storage Account**: Point-in-time recovery configured
- **Key Vault**: Soft delete enabled

## 📋 Checklist

Before deploying to production:

- [ ] Update all parameter files with production values
- [ ] Configure proper DNS and SSL certificates
- [ ] Set up backup and disaster recovery
- [ ] Configure monitoring and alerting
- [ ] Review security settings
- [ ] Test deployment in staging environment
- [ ] Document operational procedures

## 📞 Support

For issues or questions:

1. Check the troubleshooting section above
2. Review Azure deployment logs
3. Check Azure service health status
4. Contact your Azure administrator

## 📚 Additional Resources

- [Azure Bicep Documentation](https://docs.microsoft.com/azure/azure-resource-manager/bicep/)
- [Azure Container Apps Documentation](https://docs.microsoft.com/azure/container-apps/)
- [Azure AI Search Documentation](https://docs.microsoft.com/azure/search/)
- [Azure Cosmos DB Documentation](https://docs.microsoft.com/azure/cosmos-db/)
