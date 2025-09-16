"""
Service integration tests.
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from azure.core.exceptions import AzureError, ResourceNotFoundError

from src.services.cosmos_service import CosmosService
from src.services.blob_service import BlobStorageService
from src.services.search_service import SearchService
from src.services.keyvault_service import KeyVaultService
from src.services.ai_foundry_service import AIFoundryService


@pytest.fixture
def mock_cosmos_client():
    """Mock Cosmos DB client."""
    mock_client = Mock()
    mock_database = Mock()
    mock_container = Mock()
    
    mock_client.get_database_client.return_value = mock_database
    mock_database.get_container_client.return_value = mock_container
    
    return mock_client, mock_database, mock_container


@pytest.fixture
def mock_blob_client():
    """Mock Blob Storage client."""
    mock_client = Mock()
    mock_container = Mock()
    
    mock_client.get_container_client.return_value = mock_container
    
    return mock_client, mock_container


@pytest.fixture
def mock_search_client():
    """Mock Search client."""
    mock_client = Mock()
    return mock_client


@pytest.fixture
def mock_keyvault_client():
    """Mock Key Vault client."""
    mock_client = Mock()
    return mock_client


@pytest.fixture
def mock_ai_foundry_client():
    """Mock AI Foundry client."""
    mock_client = Mock()
    return mock_client


class TestCosmosService:
    """Test Cosmos DB service."""
    
    @pytest.fixture
    def cosmos_service(self, mock_cosmos_client):
        """Create Cosmos service with mocked client."""
        client, db, container = mock_cosmos_client
        
        with patch('src.services.cosmos_service.CosmosClient') as mock_cosmos:
            mock_cosmos.return_value = client
            
            service = CosmosService(
                endpoint="https://test.documents.azure.com:443/",
                key="test-key",
                database_name="CustomerSupportDB",
                container_name="conversations"
            )
            
            return service
    
    @pytest.mark.asyncio
    async def test_store_conversation(self, cosmos_service, mock_cosmos_client):
        """Test storing conversation."""
        _, _, container = mock_cosmos_client
        
        conversation = {
            "id": "test-conv-123",
            "session_id": "session-123",
            "status": "active",
            "created_at": "2024-01-01T00:00:00Z"
        }
        
        container.upsert_item.return_value = conversation
        
        result = await cosmos_service.store_conversation(conversation)
        assert result == conversation
        container.upsert_item.assert_called_once_with(conversation)
    
    @pytest.mark.asyncio
    async def test_get_conversation(self, cosmos_service, mock_cosmos_client):
        """Test getting conversation."""
        _, _, container = mock_cosmos_client
        
        conversation = {
            "id": "test-conv-123",
            "status": "active"
        }
        
        container.read_item.return_value = conversation
        
        result = await cosmos_service.get_conversation("test-conv-123")
        assert result == conversation
        container.read_item.assert_called_once_with(
            item="test-conv-123",
            partition_key="test-conv-123"
        )
    
    @pytest.mark.asyncio
    async def test_get_conversation_not_found(self, cosmos_service, mock_cosmos_client):
        """Test getting non-existent conversation."""
        _, _, container = mock_cosmos_client
        
        container.read_item.side_effect = ResourceNotFoundError("Not found")
        
        result = await cosmos_service.get_conversation("non-existent")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_query_conversations(self, cosmos_service, mock_cosmos_client):
        """Test querying conversations."""
        _, _, container = mock_cosmos_client
        
        mock_results = [
            {"id": "conv-1", "status": "active"},
            {"id": "conv-2", "status": "resolved"}
        ]
        
        container.query_items.return_value = mock_results
        
        results = await cosmos_service.query_conversations(
            status="active",
            limit=10,
            offset=0
        )
        
        assert len(results) == 2
        container.query_items.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_store_message(self, cosmos_service, mock_cosmos_client):
        """Test storing message."""
        _, _, container = mock_cosmos_client
        
        message = {
            "id": "msg-123",
            "conversation_id": "conv-123",
            "content": "Test message",
            "sender": "user"
        }
        
        container.upsert_item.return_value = message
        
        result = await cosmos_service.store_message(message)
        assert result == message


class TestBlobStorageService:
    """Test Blob Storage service."""
    
    @pytest.fixture
    def blob_service(self, mock_blob_client):
        """Create Blob service with mocked client."""
        client, container = mock_blob_client
        
        with patch('src.services.blob_service.BlobServiceClient') as mock_blob:
            mock_blob.return_value = client
            
            service = BlobStorageService(
                account_url="https://test.blob.core.windows.net",
                credential="test-key",
                container_name="knowledge-base"
            )
            
            return service
    
    @pytest.mark.asyncio
    async def test_upload_document(self, blob_service, mock_blob_client):
        """Test uploading document."""
        _, container = mock_blob_client
        
        mock_blob = Mock()
        container.upload_blob.return_value = mock_blob
        
        content = b"Test document content"
        
        result = await blob_service.upload_document(
            filename="test.txt",
            content=content,
            metadata={"category": "FAQ"}
        )
        
        assert "url" in result
        assert result["size"] == len(content)
        container.upload_blob.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_download_document(self, blob_service, mock_blob_client):
        """Test downloading document."""
        _, container = mock_blob_client
        
        mock_blob_client = Mock()
        mock_blob_client.download_blob.return_value.readall.return_value = b"Content"
        container.get_blob_client.return_value = mock_blob_client
        
        result = await blob_service.download_document("test.txt")
        
        assert result == b"Content"
        container.get_blob_client.assert_called_once_with("test.txt")
    
    @pytest.mark.asyncio
    async def test_list_documents(self, blob_service, mock_blob_client):
        """Test listing documents."""
        _, container = mock_blob_client
        
        mock_blobs = [
            Mock(name="doc1.txt", size=100),
            Mock(name="doc2.txt", size=200)
        ]
        
        container.list_blobs.return_value = mock_blobs
        
        results = await blob_service.list_documents()
        
        assert len(results) == 2
        assert results[0]["name"] == "doc1.txt"
        assert results[0]["size"] == 100


class TestSearchService:
    """Test Search service."""
    
    @pytest.fixture
    def search_service(self, mock_search_client):
        """Create Search service with mocked client."""
        with patch('src.services.search_service.SearchClient') as mock_search:
            mock_search.return_value = mock_search_client
            
            service = SearchService(
                endpoint="https://test.search.windows.net",
                credential="test-key",
                index_name="knowledge-base"
            )
            
            return service
    
    @pytest.mark.asyncio
    async def test_search_documents(self, search_service, mock_search_client):
        """Test searching documents."""
        mock_results = [
            {
                "id": "doc1",
                "content": "Test content",
                "title": "Test Document",
                "@search.score": 0.95
            }
        ]
        
        mock_search_client.search.return_value = mock_results
        
        results = await search_service.search_documents(
            query="test query",
            top=5,
            filters="category eq 'FAQ'"
        )
        
        assert len(results) == 1
        assert results[0]["title"] == "Test Document"
        mock_search_client.search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_index_document(self, search_service, mock_search_client):
        """Test indexing document."""
        document = {
            "id": "doc1",
            "title": "Test Document",
            "content": "Test content",
            "category": "FAQ"
        }
        
        mock_search_client.upload_documents.return_value = [Mock(succeeded=True)]
        
        result = await search_service.index_document(document)
        
        assert result is True
        mock_search_client.upload_documents.assert_called_once_with([document])
    
    @pytest.mark.asyncio
    async def test_semantic_search(self, search_service, mock_search_client):
        """Test semantic search."""
        mock_results = [
            {
                "id": "doc1",
                "content": "Relevant content",
                "@search.score": 0.85,
                "@search.reranker_score": 0.92
            }
        ]
        
        mock_search_client.search.return_value = mock_results
        
        results = await search_service.semantic_search(
            query="customer support question",
            top=3
        )
        
        assert len(results) == 1
        assert results[0]["@search.reranker_score"] == 0.92


class TestKeyVaultService:
    """Test Key Vault service."""
    
    @pytest.fixture
    def keyvault_service(self, mock_keyvault_client):
        """Create Key Vault service with mocked client."""
        with patch('src.services.keyvault_service.SecretClient') as mock_kv:
            mock_kv.return_value = mock_keyvault_client
            
            service = KeyVaultService(
                vault_url="https://test.vault.azure.net",
                credential=Mock()
            )
            
            return service
    
    @pytest.mark.asyncio
    async def test_get_secret(self, keyvault_service, mock_keyvault_client):
        """Test getting secret."""
        mock_secret = Mock()
        mock_secret.value = "secret-value"
        
        mock_keyvault_client.get_secret.return_value = mock_secret
        
        result = await keyvault_service.get_secret("test-secret")
        
        assert result == "secret-value"
        mock_keyvault_client.get_secret.assert_called_once_with("test-secret")
    
    @pytest.mark.asyncio
    async def test_set_secret(self, keyvault_service, mock_keyvault_client):
        """Test setting secret."""
        mock_secret = Mock()
        mock_keyvault_client.set_secret.return_value = mock_secret
        
        result = await keyvault_service.set_secret("test-secret", "secret-value")
        
        assert result is True
        mock_keyvault_client.set_secret.assert_called_once_with(
            "test-secret", "secret-value"
        )
    
    @pytest.mark.asyncio
    async def test_get_secret_not_found(self, keyvault_service, mock_keyvault_client):
        """Test getting non-existent secret."""
        mock_keyvault_client.get_secret.side_effect = ResourceNotFoundError("Not found")
        
        result = await keyvault_service.get_secret("non-existent")
        
        assert result is None


class TestAIFoundryService:
    """Test AI Foundry service."""
    
    @pytest.fixture
    def ai_foundry_service(self, mock_ai_foundry_client):
        """Create AI Foundry service with mocked client."""
        with patch('src.services.ai_foundry_service.AIFoundryClient') as mock_ai:
            mock_ai.return_value = mock_ai_foundry_client
            
            service = AIFoundryService(
                endpoint="https://test.azureml.net",
                credential=Mock(),
                project_name="test-project"
            )
            
            return service
    
    @pytest.mark.asyncio
    async def test_deploy_model(self, ai_foundry_service, mock_ai_foundry_client):
        """Test deploying model."""
        mock_deployment = Mock()
        mock_deployment.id = "deployment-123"
        mock_deployment.status = "Succeeded"
        
        mock_ai_foundry_client.deploy_model.return_value = mock_deployment
        
        result = await ai_foundry_service.deploy_model(
            model_name="gpt-4o",
            deployment_config={
                "instance_type": "Standard_DS3_v2",
                "instance_count": 1
            }
        )
        
        assert result["deployment_id"] == "deployment-123"
        assert result["status"] == "Succeeded"
    
    @pytest.mark.asyncio
    async def test_get_model_endpoint(self, ai_foundry_service, mock_ai_foundry_client):
        """Test getting model endpoint."""
        mock_endpoint = Mock()
        mock_endpoint.scoring_uri = "https://test-endpoint.azureml.net/score"
        mock_endpoint.swagger_uri = "https://test-endpoint.azureml.net/swagger.json"
        
        mock_ai_foundry_client.get_endpoint.return_value = mock_endpoint
        
        result = await ai_foundry_service.get_model_endpoint("deployment-123")
        
        assert result["scoring_uri"] == "https://test-endpoint.azureml.net/score"
        assert result["swagger_uri"] == "https://test-endpoint.azureml.net/swagger.json"
    
    @pytest.mark.asyncio
    async def test_list_models(self, ai_foundry_service, mock_ai_foundry_client):
        """Test listing available models."""
        mock_models = [
            Mock(name="gpt-4o", version="1.0"),
            Mock(name="phi-3", version="2.0")
        ]
        
        mock_ai_foundry_client.list_models.return_value = mock_models
        
        results = await ai_foundry_service.list_models()
        
        assert len(results) == 2
        assert results[0]["name"] == "gpt-4o"
        assert results[1]["name"] == "phi-3"


class TestServiceErrorHandling:
    """Test error handling across services."""
    
    @pytest.mark.asyncio
    async def test_cosmos_connection_error(self):
        """Test Cosmos DB connection error."""
        with patch('src.services.cosmos_service.CosmosClient') as mock_cosmos:
            mock_cosmos.side_effect = AzureError("Connection failed")
            
            with pytest.raises(AzureError):
                CosmosService(
                    endpoint="https://test.documents.azure.com:443/",
                    key="test-key",
                    database_name="test",
                    container_name="test"
                )
    
    @pytest.mark.asyncio
    async def test_blob_upload_error(self, mock_blob_client):
        """Test Blob Storage upload error."""
        client, container = mock_blob_client
        
        with patch('src.services.blob_service.BlobServiceClient') as mock_blob:
            mock_blob.return_value = client
            container.upload_blob.side_effect = AzureError("Upload failed")
            
            service = BlobStorageService(
                account_url="https://test.blob.core.windows.net",
                credential="test-key",
                container_name="test"
            )
            
            with pytest.raises(AzureError):
                await service.upload_document("test.txt", b"content")
    
    @pytest.mark.asyncio
    async def test_search_index_error(self, mock_search_client):
        """Test Search service indexing error."""
        with patch('src.services.search_service.SearchClient') as mock_search:
            mock_search.return_value = mock_search_client
            mock_search_client.upload_documents.side_effect = AzureError("Index failed")
            
            service = SearchService(
                endpoint="https://test.search.windows.net",
                credential="test-key",
                index_name="test"
            )
            
            with pytest.raises(AzureError):
                await service.index_document({"id": "1", "content": "test"})


if __name__ == "__main__":
    pytest.main([__file__])
