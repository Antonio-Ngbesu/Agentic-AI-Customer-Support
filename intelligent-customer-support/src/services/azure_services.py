"""
Azure service integrations for the Customer Support Agent System.
"""

from typing import Optional, List, Dict, Any
import asyncio
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.cosmos import CosmosClient
from azure.storage.blob import BlobServiceClient
from azure.search.documents import SearchClient
from azure.keyvault.secrets import SecretClient
from azure.core.exceptions import AzureError
import structlog

from src.utils.config import settings
from src.utils.logging import get_logger, log_azure_operation

logger = get_logger(__name__)


class AzureCredentialManager:
    """Manages Azure authentication credentials."""
    
    def __init__(self):
        self._credential: Optional[Any] = None
    
    def get_credential(self) -> Any:
        """Get Azure credential for authentication."""
        if self._credential is None:
            if all([settings.azure_client_id, settings.azure_client_secret, settings.azure_tenant_id]):
                self._credential = ClientSecretCredential(
                    tenant_id=settings.azure_tenant_id,
                    client_id=settings.azure_client_id,
                    client_secret=settings.azure_client_secret
                )
                logger.info("Using service principal authentication")
            else:
                self._credential = DefaultAzureCredential()
                logger.info("Using default Azure credential")
        
        return self._credential


class CosmosDBService:
    """Service for Azure Cosmos DB operations."""
    
    def __init__(self):
        self.credential_manager = AzureCredentialManager()
        self._client: Optional[CosmosClient] = None
        self._database = None
        self._container = None
    
    def _get_client(self) -> CosmosClient:
        """Get or create Cosmos DB client."""
        if self._client is None:
            if settings.azure_cosmos_key:
                self._client = CosmosClient(
                    url=settings.azure_cosmos_endpoint,
                    credential=settings.azure_cosmos_key
                )
            else:
                self._client = CosmosClient(
                    url=settings.azure_cosmos_endpoint,
                    credential=self.credential_manager.get_credential()
                )
            logger.info("Cosmos DB client initialized")
        
        return self._client
    
    def _get_container(self):
        """Get or create container reference."""
        if self._container is None:
            client = self._get_client()
            self._database = client.get_database_client(settings.azure_cosmos_database_name)
            self._container = self._database.get_container_client(settings.azure_cosmos_container_name)
        
        return self._container
    
    async def create_conversation(self, conversation_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new conversation in Cosmos DB."""
        try:
            container = self._get_container()
            result = container.create_item(body=conversation_data)
            
            log_azure_operation(
                "cosmos_create_conversation",
                conversation_id=conversation_data.get("id"),
                status="success"
            )
            
            return result
        except AzureError as e:
            logger.error("Failed to create conversation", error=str(e))
            raise
    
    async def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation by ID."""
        try:
            container = self._get_container()
            result = container.read_item(item=conversation_id, partition_key=conversation_id)
            
            log_azure_operation(
                "cosmos_get_conversation",
                conversation_id=conversation_id,
                status="success"
            )
            
            return result
        except AzureError as e:
            if "NotFound" in str(e):
                return None
            logger.error("Failed to get conversation", conversation_id=conversation_id, error=str(e))
            raise
    
    async def update_conversation(self, conversation_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Update conversation data."""
        try:
            container = self._get_container()
            # Get existing conversation
            existing = await self.get_conversation(conversation_id)
            if not existing:
                raise ValueError(f"Conversation {conversation_id} not found")
            
            # Apply updates
            existing.update(updates)
            result = container.replace_item(item=conversation_id, body=existing)
            
            log_azure_operation(
                "cosmos_update_conversation",
                conversation_id=conversation_id,
                status="success"
            )
            
            return result
        except AzureError as e:
            logger.error("Failed to update conversation", conversation_id=conversation_id, error=str(e))
            raise
    
    async def query_conversations(self, query: str, parameters: List = None) -> List[Dict[str, Any]]:
        """Execute a query against conversations."""
        try:
            container = self._get_container()
            results = list(container.query_items(
                query=query,
                parameters=parameters or [],
                enable_cross_partition_query=True
            ))
            
            log_azure_operation(
                "cosmos_query_conversations",
                query=query,
                result_count=len(results),
                status="success"
            )
            
            return results
        except AzureError as e:
            logger.error("Failed to query conversations", query=query, error=str(e))
            raise


class BlobStorageService:
    """Service for Azure Blob Storage operations."""
    
    def __init__(self):
        self.credential_manager = AzureCredentialManager()
        self._client: Optional[BlobServiceClient] = None
    
    def _get_client(self) -> BlobServiceClient:
        """Get or create Blob Storage client."""
        if self._client is None:
            if settings.azure_storage_account_key:
                account_url = f"https://{settings.azure_storage_account_name}.blob.core.windows.net"
                self._client = BlobServiceClient(
                    account_url=account_url,
                    credential=settings.azure_storage_account_key
                )
            else:
                account_url = f"https://{settings.azure_storage_account_name}.blob.core.windows.net"
                self._client = BlobServiceClient(
                    account_url=account_url,
                    credential=self.credential_manager.get_credential()
                )
            logger.info("Blob Storage client initialized")
        
        return self._client
    
    async def upload_data(self, blob_name: str, data: bytes) -> str:
        """Upload data to blob storage."""
        try:
            client = self._get_client()
            blob_client = client.get_blob_client(
                container=settings.azure_storage_container_name,
                blob=blob_name
            )
            
            blob_client.upload_blob(data, overwrite=True)
            
            log_azure_operation(
                "blob_upload",
                blob_name=blob_name,
                size_bytes=len(data),
                status="success"
            )
            
            return blob_client.url
        except AzureError as e:
            logger.error("Failed to upload blob", blob_name=blob_name, error=str(e))
            raise
    
    async def download_data(self, blob_name: str) -> bytes:
        """Download data from blob storage."""
        try:
            client = self._get_client()
            blob_client = client.get_blob_client(
                container=settings.azure_storage_container_name,
                blob=blob_name
            )
            
            data = blob_client.download_blob().readall()
            
            log_azure_operation(
                "blob_download",
                blob_name=blob_name,
                size_bytes=len(data),
                status="success"
            )
            
            return data
        except AzureError as e:
            logger.error("Failed to download blob", blob_name=blob_name, error=str(e))
            raise


class AISearchService:
    """Service for Azure AI Search operations."""
    
    def __init__(self):
        self.credential_manager = AzureCredentialManager()
        self._client: Optional[SearchClient] = None
    
    def _get_client(self) -> SearchClient:
        """Get or create AI Search client."""
        if self._client is None:
            if settings.azure_search_key:
                from azure.core.credentials import AzureKeyCredential
                self._client = SearchClient(
                    endpoint=settings.azure_search_endpoint,
                    index_name=settings.azure_search_index_name,
                    credential=AzureKeyCredential(settings.azure_search_key)
                )
            else:
                self._client = SearchClient(
                    endpoint=settings.azure_search_endpoint,
                    index_name=settings.azure_search_index_name,
                    credential=self.credential_manager.get_credential()
                )
            logger.info("AI Search client initialized")
        
        return self._client
    
    async def search_documents(
        self,
        query: str,
        top: int = 5,
        filter_expression: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search documents in the index."""
        try:
            client = self._get_client()
            
            search_results = client.search(
                search_text=query,
                top=top,
                filter=filter_expression,
                include_total_count=True
            )
            
            documents = []
            for result in search_results:
                documents.append({
                    "score": result["@search.score"],
                    "content": result,
                })
            
            log_azure_operation(
                "search_documents",
                query=query,
                result_count=len(documents),
                status="success"
            )
            
            return documents
        except AzureError as e:
            logger.error("Failed to search documents", query=query, error=str(e))
            raise
    
    async def upload_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Upload documents to the search index."""
        try:
            client = self._get_client()
            result = client.upload_documents(documents)
            
            log_azure_operation(
                "upload_documents",
                document_count=len(documents),
                status="success"
            )
            
            return result
        except AzureError as e:
            logger.error("Failed to upload documents", document_count=len(documents), error=str(e))
            raise


class KeyVaultService:
    """Service for Azure Key Vault operations."""
    
    def __init__(self):
        self.credential_manager = AzureCredentialManager()
        self._client: Optional[SecretClient] = None
    
    def _get_client(self) -> SecretClient:
        """Get or create Key Vault client."""
        if self._client is None:
            self._client = SecretClient(
                vault_url=settings.azure_keyvault_url,
                credential=self.credential_manager.get_credential()
            )
            logger.info("Key Vault client initialized")
        
        return self._client
    
    async def get_secret(self, secret_name: str) -> str:
        """Get secret from Key Vault."""
        try:
            client = self._get_client()
            secret = client.get_secret(secret_name)
            
            log_azure_operation(
                "keyvault_get_secret",
                secret_name=secret_name,
                status="success"
            )
            
            return secret.value
        except AzureError as e:
            logger.error("Failed to get secret", secret_name=secret_name, error=str(e))
            raise
    
    async def set_secret(self, secret_name: str, secret_value: str) -> None:
        """Set secret in Key Vault."""
        try:
            client = self._get_client()
            client.set_secret(secret_name, secret_value)
            
            log_azure_operation(
                "keyvault_set_secret",
                secret_name=secret_name,
                status="success"
            )
        except AzureError as e:
            logger.error("Failed to set secret", secret_name=secret_name, error=str(e))
            raise


# Service instances
cosmos_service = CosmosDBService()
blob_service = BlobStorageService()
search_service = AISearchService()
keyvault_service = KeyVaultService()
