"""
Unit tests for the agent system.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from src.agents.base import BaseAgent, AgentOrchestrator
from src.agents.router_agent import RouterAgent
from src.models import AgentType, QueryType


class TestBaseAgent:
    """Test the base agent functionality."""
    
    def test_agent_initialization(self):
        """Test agent initialization."""
        
        class TestAgent(BaseAgent):
            async def process(self, input_data, context=None):
                return self._create_response("test", 1.0)
        
        agent = TestAgent(AgentType.ROUTER, "test_agent")
        assert agent.agent_type == AgentType.ROUTER
        assert agent.name == "test_agent"
    
    @pytest.mark.asyncio
    async def test_create_response(self):
        """Test response creation."""
        
        class TestAgent(BaseAgent):
            async def process(self, input_data, context=None):
                return self._create_response(
                    content="test response",
                    confidence=0.95,
                    reasoning="test reasoning",
                    processing_time_ms=100.0
                )
        
        agent = TestAgent(AgentType.ROUTER, "test_agent")
        response = await agent.process({})
        
        assert response.content == "test response"
        assert response.confidence == 0.95
        assert response.reasoning == "test reasoning"
        assert response.processing_time_ms == 100.0


class TestAgentOrchestrator:
    """Test the agent orchestrator."""
    
    def setup_method(self):
        """Set up test environment."""
        self.orchestrator = AgentOrchestrator()
    
    def test_agent_registration(self):
        """Test agent registration."""
        
        class TestAgent(BaseAgent):
            async def process(self, input_data, context=None):
                return self._create_response("test", 1.0)
        
        agent = TestAgent(AgentType.ROUTER, "test_router")
        self.orchestrator.register_agent(agent)
        
        status = self.orchestrator.get_agent_status()
        assert AgentType.ROUTER.value in status["registered_agents"]
        assert status["total_agents"] == 1
    
    @pytest.mark.asyncio
    async def test_query_processing_without_agents(self):
        """Test query processing when no agents are registered."""
        
        # This should handle the case gracefully
        with pytest.raises(ValueError, match="Router agent not registered"):
            await self.orchestrator.process_query(
                query="test query",
                conversation_id="test-conv-123"
            )


class TestRouterAgent:
    """Test the router agent."""
    
    def setup_method(self):
        """Set up test environment."""
        # Mock the OpenAI client to avoid actual API calls
        self.mock_client = Mock()
        
    @pytest.mark.asyncio
    async def test_router_agent_initialization(self):
        """Test router agent initialization."""
        with patch('src.agents.router_agent.AzureOpenAI') as mock_openai:
            mock_openai.return_value = self.mock_client
            
            agent = RouterAgent()
            assert agent.agent_type == AgentType.ROUTER
            assert agent.name == "router"
    
    @pytest.mark.asyncio
    async def test_fallback_classification(self):
        """Test fallback classification when AI fails."""
        with patch('src.agents.router_agent.AzureOpenAI') as mock_openai:
            mock_openai.return_value = self.mock_client
            
            agent = RouterAgent()
            
            # Test order-related query
            result = agent._fallback_classification("What's the status of my order #12345?")
            assert result["query_type"] == QueryType.ORDER_STATUS.value
            assert result["confidence"] == 0.6
            
            # Test product-related query
            result = agent._fallback_classification("Tell me about your laptops")
            assert result["query_type"] == QueryType.PRODUCT_INQUIRY.value
            
            # Test general query
            result = agent._fallback_classification("Hello there")
            assert result["query_type"] == QueryType.GENERAL.value
    
    def test_entity_extraction(self):
        """Test entity extraction."""
        with patch('src.agents.router_agent.AzureOpenAI') as mock_openai:
            mock_openai.return_value = self.mock_client
            
            agent = RouterAgent()
            
            # Test order number extraction
            entities = asyncio.run(agent._extract_entities(
                "My order #ORD123456 hasn't arrived", 
                QueryType.ORDER_STATUS.value
            ))
            assert "order_number" in entities
            assert entities["order_number"] == "ORD123456"
            
            # Test email extraction
            entities = asyncio.run(agent._extract_entities(
                "Please send updates to john.doe@example.com",
                QueryType.GENERAL.value
            ))
            assert "email" in entities
            assert entities["email"] == "john.doe@example.com"


@pytest.fixture
def mock_azure_services():
    """Mock Azure services for testing."""
    with patch('src.services.azure_services.cosmos_service') as mock_cosmos, \
         patch('src.services.azure_services.search_service') as mock_search:
        
        mock_cosmos.get_conversation = AsyncMock(return_value=None)
        mock_cosmos.create_conversation = AsyncMock(return_value={"id": "test"})
        
        mock_search.search_documents = AsyncMock(return_value=[])
        
        yield {
            "cosmos": mock_cosmos,
            "search": mock_search
        }


class TestIntegration:
    """Integration tests for the complete system."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_query_processing(self, mock_azure_services):
        """Test complete query processing flow."""
        
        # Mock all the OpenAI clients
        with patch('src.agents.router_agent.AzureOpenAI') as mock_router_openai, \
             patch('src.agents.response_agent.AzureOpenAI') as mock_response_openai, \
             patch('src.agents.escalation_agent.AzureOpenAI') as mock_escalation_openai, \
             patch('src.agents.retrieval_agent.AzureOpenAI') as mock_retrieval_openai:
            
            # Setup mock responses
            mock_router_response = Mock()
            mock_router_response.choices = [Mock()]
            mock_router_response.choices[0].message.content = '''
            {
                "query_type": "order_status",
                "confidence": 0.95,
                "intent": "check_order",
                "reasoning": "Customer asking about order status",
                "routing_decision": "response_agent",
                "needs_retrieval": true,
                "urgency": "medium"
            }
            '''
            
            mock_response_response = Mock()
            mock_response_response.choices = [Mock()]
            mock_response_response.choices[0].message.content = "I'd be happy to help you check your order status."
            
            mock_router_openai.return_value.chat.completions.create.return_value = mock_router_response
            mock_response_openai.return_value.chat.completions.create.return_value = mock_response_response
            mock_escalation_openai.return_value.chat.completions.create.return_value = mock_response_response
            mock_retrieval_openai.return_value.embeddings.create.return_value = Mock(data=[Mock(embedding=[0.1]*1536)])
            
            # Initialize agents
            from src.agents import initialize_agents
            agents = initialize_agents()
            
            # Process a query
            response = await agents["orchestrator"].process_query(
                query="What's the status of my order #12345?",
                conversation_id="test-conv-123"
            )
            
            # Verify response
            assert response.content is not None
            assert response.confidence > 0
            assert response.agent_type == AgentType.RESPONSE
            assert "agent_chain" in response.metadata


if __name__ == "__main__":
    pytest.main([__file__])
