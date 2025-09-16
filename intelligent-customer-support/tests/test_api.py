"""
API integration tests.
"""

import pytest
import asyncio
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock

from src.api.main import app
from src.models import CustomerQuery


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_orchestrator():
    """Mock the agent orchestrator."""
    with patch('src.api.main.orchestrator') as mock:
        mock_response = Mock()
        mock_response.content = "Test response"
        mock_response.confidence = 0.95
        mock_response.metadata = {
            "escalated": False,
            "agent_chain": ["router", "response"],
            "suggested_actions": []
        }
        
        mock.process_query = AsyncMock(return_value=mock_response)
        mock.get_agent_status.return_value = {
            "registered_agents": ["router", "retrieval", "response", "escalation"],
            "total_agents": 4
        }
        
        yield mock


class TestHealthEndpoint:
    """Test health check endpoint."""
    
    def test_health_check_healthy(self, client, mock_orchestrator):
        """Test healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "1.0.0"
        assert "dependencies" in data
    
    def test_health_check_unhealthy(self, client):
        """Test unhealthy status when agents not registered."""
        with patch('src.api.main.orchestrator') as mock:
            mock.get_agent_status.return_value = {
                "registered_agents": [],
                "total_agents": 0
            }
            
            response = client.get("/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "unhealthy"


class TestMetricsEndpoint:
    """Test metrics endpoint."""
    
    def test_get_metrics(self, client, mock_orchestrator):
        """Test metrics retrieval."""
        response = client.get("/metrics")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_conversations" in data
        assert "average_response_time_ms" in data
        assert "accuracy_rate" in data
        assert "uptime_percentage" in data


class TestQueryEndpoint:
    """Test query processing endpoint."""
    
    def test_process_query_success(self, client, mock_orchestrator):
        """Test successful query processing."""
        
        query_data = {
            "content": "What's the status of my order?",
            "session_id": "test-session-123",
            "context": {}
        }
        
        response = client.post("/query", json=query_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["response"] == "Test response"
        assert data["confidence"] == 0.95
        assert data["escalated"] is False
        assert "processing_time_ms" in data
        assert "agent_chain" in data
    
    def test_process_query_with_conversation_id(self, client, mock_orchestrator):
        """Test query with existing conversation ID."""
        
        query_data = {
            "content": "Follow up question",
            "conversation_id": "existing-conv-123",
            "session_id": "test-session-123",
            "context": {}
        }
        
        response = client.post("/query", json=query_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["conversation_id"] == "existing-conv-123"
    
    def test_process_query_escalated(self, client):
        """Test escalated query response."""
        
        with patch('src.api.main.orchestrator') as mock:
            mock_response = Mock()
            mock_response.content = "I'll escalate this to our team"
            mock_response.confidence = 0.3
            mock_response.metadata = {
                "escalated": True,
                "escalation_reason": "Low confidence",
                "agent_chain": ["router", "response", "escalation"],
                "suggested_actions": ["Contact support"]
            }
            
            mock.process_query = AsyncMock(return_value=mock_response)
            
            query_data = {
                "content": "I'm extremely angry about this!",
                "session_id": "test-session-123",
                "context": {}
            }
            
            response = client.post("/query", json=query_data)
            assert response.status_code == 200
            
            data = response.json()
            assert data["escalated"] is True
            assert data["escalation_reason"] == "Low confidence"
    
    def test_process_query_validation_error(self, client):
        """Test query validation error."""
        
        # Missing required content field
        query_data = {
            "session_id": "test-session-123",
            "context": {}
        }
        
        response = client.post("/query", json=query_data)
        assert response.status_code == 422  # Validation error
    
    def test_process_query_empty_content(self, client):
        """Test query with empty content."""
        
        query_data = {
            "content": "",
            "session_id": "test-session-123",
            "context": {}
        }
        
        response = client.post("/query", json=query_data)
        assert response.status_code == 422  # Validation error


class TestConversationEndpoints:
    """Test conversation management endpoints."""
    
    def test_get_conversation_not_found(self, client):
        """Test getting non-existent conversation."""
        
        with patch('src.services.azure_services.cosmos_service') as mock_cosmos:
            mock_cosmos.get_conversation = AsyncMock(return_value=None)
            
            response = client.get("/conversations/non-existent-id")
            assert response.status_code == 404
    
    def test_get_conversation_success(self, client):
        """Test successful conversation retrieval."""
        
        mock_conversation = {
            "id": "test-conv-123",
            "status": "active",
            "messages": [
                {
                    "id": "msg-1",
                    "sender": "user",
                    "content": "Test message",
                    "timestamp": "2024-01-01T00:00:00Z"
                }
            ]
        }
        
        with patch('src.services.azure_services.cosmos_service') as mock_cosmos:
            mock_cosmos.get_conversation = AsyncMock(return_value=mock_conversation)
            
            response = client.get("/conversations/test-conv-123")
            assert response.status_code == 200
            
            data = response.json()
            assert data["id"] == "test-conv-123"
            assert len(data["messages"]) == 1
    
    def test_list_conversations(self, client):
        """Test listing conversations."""
        
        mock_conversations = [
            {"id": "conv-1", "status": "active"},
            {"id": "conv-2", "status": "resolved"}
        ]
        
        with patch('src.services.azure_services.cosmos_service') as mock_cosmos:
            mock_cosmos.query_conversations = AsyncMock(return_value=mock_conversations)
            
            response = client.get("/conversations")
            assert response.status_code == 200
            
            data = response.json()
            assert data["total"] == 2
            assert len(data["conversations"]) == 2
    
    def test_list_conversations_with_filters(self, client):
        """Test listing conversations with filters."""
        
        mock_conversations = [
            {"id": "conv-1", "status": "active"}
        ]
        
        with patch('src.services.azure_services.cosmos_service') as mock_cosmos:
            mock_cosmos.query_conversations = AsyncMock(return_value=mock_conversations)
            
            response = client.get("/conversations?status=active&limit=5&offset=0")
            assert response.status_code == 200
            
            data = response.json()
            assert data["limit"] == 5
            assert data["offset"] == 0


class TestAgentStatusEndpoint:
    """Test agent status endpoint."""
    
    def test_get_agent_status(self, client, mock_orchestrator):
        """Test agent status retrieval."""
        
        response = client.get("/agents/status")
        assert response.status_code == 200
        
        data = response.json()
        assert "registered_agents" in data
        assert "total_agents" in data
        assert data["total_agents"] == 4


class TestRootEndpoint:
    """Test root endpoint."""
    
    def test_root_endpoint(self, client):
        """Test root endpoint returns API info."""
        
        response = client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Intelligent Customer Support Agent System"
        assert data["version"] == "1.0.0"
        assert "docs_url" in data


class TestErrorHandling:
    """Test error handling scenarios."""
    
    def test_internal_server_error(self, client):
        """Test internal server error handling."""
        
        with patch('src.api.main.orchestrator') as mock:
            mock.process_query = AsyncMock(side_effect=Exception("Test error"))
            
            query_data = {
                "content": "Test query",
                "session_id": "test-session-123",
                "context": {}
            }
            
            response = client.post("/query", json=query_data)
            assert response.status_code == 200  # Should return graceful error response
            
            data = response.json()
            assert data["confidence"] == 0.0
            assert data["escalated"] is True
            assert data["escalation_reason"] == "System error"


if __name__ == "__main__":
    pytest.main([__file__])
