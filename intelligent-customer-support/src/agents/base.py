"""
Base agent class and core agent framework for the Customer Support System.
"""

import time
import uuid
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime

from src.models import AgentResponse, AgentType, ToolCall
from src.utils.config import settings
from src.utils.logging import get_logger, log_agent_interaction

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Base class for all agents in the system."""
    
    def __init__(self, agent_type: AgentType, name: str):
        self.agent_type = agent_type
        self.name = name
        self.logger = get_logger(f"agent.{name}")
    
    @abstractmethod
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any] = None) -> AgentResponse:
        """Process input and return agent response."""
        pass
    
    def _create_response(
        self,
        content: str,
        confidence: float,
        reasoning: Optional[str] = None,
        tool_calls: List[ToolCall] = None,
        metadata: Dict[str, Any] = None,
        processing_time_ms: float = 0.0
    ) -> AgentResponse:
        """Create a standardized agent response."""
        return AgentResponse(
            agent_type=self.agent_type,
            content=content,
            confidence=confidence,
            reasoning=reasoning,
            tool_calls=[call.dict() for call in (tool_calls or [])],
            metadata=metadata or {},
            processing_time_ms=processing_time_ms
        )
    
    async def _call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> ToolCall:
        """Execute a tool call and return the result."""
        start_time = time.time()
        
        try:
            # This will be implemented with actual tool registry
            result = await self._execute_tool(tool_name, parameters)
            
            execution_time = (time.time() - start_time) * 1000
            
            return ToolCall(
                tool_name=tool_name,
                parameters=parameters,
                result=result,
                success=True,
                execution_time_ms=execution_time
            )
        
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            self.logger.error(f"Tool execution failed", tool=tool_name, error=str(e))
            
            return ToolCall(
                tool_name=tool_name,
                parameters=parameters,
                result=None,
                success=False,
                error_message=str(e),
                execution_time_ms=execution_time
            )
    
    async def _execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Any:
        """Execute the actual tool logic. Override in specific agents."""
        raise NotImplementedError(f"Tool {tool_name} not implemented")
    
    def _validate_input(self, input_data: Dict[str, Any], required_fields: List[str]) -> None:
        """Validate required fields in input data."""
        missing_fields = [field for field in required_fields if field not in input_data]
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")


class AgentOrchestrator:
    """Orchestrates the multi-agent workflow."""
    
    def __init__(self):
        self.agents: Dict[AgentType, BaseAgent] = {}
        self.logger = get_logger("agent_orchestrator")
    
    def register_agent(self, agent: BaseAgent) -> None:
        """Register an agent with the orchestrator."""
        self.agents[agent.agent_type] = agent
        self.logger.info(f"Agent registered", agent_type=agent.agent_type.value, agent_name=agent.name)
    
    async def process_query(
        self,
        query: str,
        conversation_id: str,
        context: Dict[str, Any] = None
    ) -> AgentResponse:
        """Process a customer query through the agent pipeline."""
        start_time = time.time()
        agent_chain = []
        
        try:
            # Step 1: Route the query
            router_agent = self.agents.get(AgentType.ROUTER)
            if not router_agent:
                raise ValueError("Router agent not registered")
            
            router_response = await router_agent.process(
                {"query": query, "conversation_id": conversation_id},
                context
            )
            agent_chain.append(AgentType.ROUTER)
            
            # Step 2: Retrieve relevant information if needed
            retrieval_agent = self.agents.get(AgentType.RETRIEVAL)
            if retrieval_agent and router_response.confidence > 0.5:
                retrieval_response = await retrieval_agent.process(
                    {
                        "query": query,
                        "query_type": router_response.metadata.get("query_type"),
                        "conversation_id": conversation_id
                    },
                    context
                )
                agent_chain.append(AgentType.RETRIEVAL)
                
                # Add retrieval results to context
                if context is None:
                    context = {}
                context["retrieval_results"] = retrieval_response.metadata.get("documents", [])
            
            # Step 3: Generate response
            response_agent = self.agents.get(AgentType.RESPONSE)
            if not response_agent:
                raise ValueError("Response agent not registered")
            
            response_input = {
                "query": query,
                "conversation_id": conversation_id,
                "router_result": router_response.dict(),
            }
            
            if "retrieval_results" in (context or {}):
                response_input["retrieval_results"] = context["retrieval_results"]
            
            final_response = await response_agent.process(response_input, context)
            agent_chain.append(AgentType.RESPONSE)
            
            # Step 4: Check for escalation
            escalation_agent = self.agents.get(AgentType.ESCALATION)
            if escalation_agent and final_response.confidence < 0.7:
                escalation_response = await escalation_agent.process(
                    {
                        "query": query,
                        "conversation_id": conversation_id,
                        "response": final_response.dict(),
                        "confidence": final_response.confidence
                    },
                    context
                )
                agent_chain.append(AgentType.ESCALATION)
                
                if escalation_response.metadata.get("escalated", False):
                    final_response.metadata["escalated"] = True
                    final_response.metadata["escalation_reason"] = escalation_response.content
            
            # Log the interaction
            processing_time = (time.time() - start_time) * 1000
            final_response.metadata["agent_chain"] = [agent.value for agent in agent_chain]
            final_response.metadata["total_processing_time_ms"] = processing_time
            
            log_agent_interaction(
                agent_name="orchestrator",
                query=query,
                response=final_response.content,
                duration_ms=processing_time,
                agent_chain=agent_chain,
                confidence=final_response.confidence
            )
            
            return final_response
            
        except Exception as e:
            self.logger.error("Agent orchestration failed", error=str(e), conversation_id=conversation_id)
            
            # Return error response
            processing_time = (time.time() - start_time) * 1000
            return AgentResponse(
                agent_type=AgentType.RESPONSE,
                content="I apologize, but I'm experiencing technical difficulties. Please try again later or contact support.",
                confidence=0.0,
                reasoning=f"System error: {str(e)}",
                metadata={
                    "error": True,
                    "error_message": str(e),
                    "agent_chain": [agent.value for agent in agent_chain],
                    "total_processing_time_ms": processing_time
                },
                processing_time_ms=processing_time
            )
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all registered agents."""
        return {
            "registered_agents": [agent_type.value for agent_type in self.agents.keys()],
            "total_agents": len(self.agents),
            "timestamp": datetime.utcnow().isoformat()
        }


class AgentContext:
    """Manages context and state across agent interactions."""
    
    def __init__(self):
        self.data: Dict[str, Any] = {}
        self.conversation_history: List[Dict[str, Any]] = []
    
    def add_message(self, role: str, content: str, metadata: Dict[str, Any] = None) -> None:
        """Add a message to the conversation history."""
        message = {
            "id": str(uuid.uuid4()),
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {}
        }
        self.conversation_history.append(message)
    
    def get_recent_messages(self, count: int = 5) -> List[Dict[str, Any]]:
        """Get the most recent messages."""
        return self.conversation_history[-count:]
    
    def set_data(self, key: str, value: Any) -> None:
        """Set context data."""
        self.data[key] = value
    
    def get_data(self, key: str, default: Any = None) -> Any:
        """Get context data."""
        return self.data.get(key, default)
    
    def clear(self) -> None:
        """Clear all context data and history."""
        self.data.clear()
        self.conversation_history.clear()


# Global orchestrator instance
orchestrator = AgentOrchestrator()
