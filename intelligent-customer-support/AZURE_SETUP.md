# 🚀 Azure Environment Setup Guide

## Current Status

✅ Demo application is running successfully on your local machine
✅ Environment file (.env) is configured with placeholders

## Step-by-Step Azure Setup

### 1. **Azure Account Prerequisites**

- [ ] Active Azure subscription
- [ ] Azure CLI installed (`az login`)
- [ ] Sufficient permissions to create resources

### 2. **Core Azure Resources Needed**

#### **A. Azure AI Foundry / OpenAI Service**

```bash
# Create an OpenAI resource
az cognitiveservices account create \
  --name "customer-support-openai" \
  --resource-group "rg-customer-support" \
  --location "eastus" \
  --kind "OpenAI" \
  --sku "S0"
```

**Get the values for:**

- `AZURE_AI_ENDPOINT`: From the Azure portal resource overview
- `AZURE_AI_KEY`: From the resource's "Keys and Endpoint" section

#### **B. Cosmos DB (for conversation storage)**

```bash
# Create Cosmos DB account
az cosmosdb create \
  --name "customer-support-cosmos" \
  --resource-group "rg-customer-support" \
  --location "eastus"
```

**Get the values for:**

- `AZURE_COSMOS_ENDPOINT`: From portal overview
- `AZURE_COSMOS_KEY`: From "Keys" section

#### **C. Azure Search (for knowledge base)**

```bash
# Create Search service
az search service create \
  --name "customer-support-search" \
  --resource-group "rg-customer-support" \
  --location "eastus" \
  --sku "Basic"
```

**Get the values for:**

- `AZURE_SEARCH_ENDPOINT`: From portal overview
- `AZURE_SEARCH_KEY`: From "Keys" section

#### **D. Storage Account (for documents/files)**

```bash
# Create storage account
az storage account create \
  --name "customersupportstorage" \
  --resource-group "rg-customer-support" \
  --location "eastus" \
  --sku "Standard_LRS"
```

**Get the values for:**

- `AZURE_STORAGE_ACCOUNT_NAME`: Storage account name
- `AZURE_STORAGE_ACCOUNT_KEY`: From "Access keys" section

### 3. **Service Principal (for authentication)**

```bash
# Create service principal
az ad sp create-for-rbac --name "customer-support-sp" \
  --role contributor \
  --scopes /subscriptions/{subscription-id}/resourceGroups/rg-customer-support
```

**Get the values for:**

- `AZURE_CLIENT_ID`: Application ID from command output
- `AZURE_CLIENT_SECRET`: Password from command output
- `AZURE_TENANT_ID`: Tenant from command output

### 4. **Automated Deployment Option**

Instead of manual setup, you can use the provided Bicep templates:

```bash
# Deploy all resources at once
cd infrastructure
az deployment group create \
  --resource-group "rg-customer-support" \
  --template-file main.bicep \
  --parameters @parameters.json
```

### 5. **Quick Start Values**

For immediate testing without full Azure setup, you can use these minimal values:

```env
# Minimal configuration for demo
ENVIRONMENT=development
LOG_LEVEL=INFO

# Azure basics (get from Azure portal)
AZURE_TENANT_ID=your-tenant-id-here
AZURE_SUBSCRIPTION_ID=your-subscription-id-here

# Optional OpenAI for enhanced responses
OPENAI_API_KEY=sk-your-openai-key-here
```

## 🎯 **What You Need Right Now**

### **For Demo Purposes (Current State):**

Your application is already working! The demo version doesn't require Azure services.

### **For Production/Portfolio Enhancement:**

1. **OpenAI API Key**: Get from https://platform.openai.com/api-keys
2. **Basic Azure Subscription**: For deploying to cloud

### **For Full Enterprise Solution:**

Complete all Azure services listed above.

## 🔄 **Migration Path**

1. **Phase 1** (NOW): Demo working locally ✅
2. **Phase 2**: Add OpenAI API key for better responses
3. **Phase 3**: Add Azure Cosmos DB for persistence
4. **Phase 4**: Deploy to Azure Container Apps
5. **Phase 5**: Add monitoring and scaling

## 🆘 **Need Help?**

Run this command to check your current Azure setup:

```bash
az account show
az group list
```

Would you like me to help you with any specific step?
