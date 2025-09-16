"""
Agent initialization and registration module.
"""

from src.agents.base import orchestrator
from src.agents.router_agent import RouterAgent
from src.agents.retrieval_agent import RetrievalAgent
from src.agents.response_agent import ResponseAgent
from src.agents.escalation_agent import EscalationAgent
from src.utils.logging import get_logger

logger = get_logger(__name__)


def initialize_agents():
    """Initialize and register all agents with the orchestrator."""
    try:
        # Initialize agents
        router_agent = RouterAgent()
        retrieval_agent = RetrievalAgent()
        response_agent = ResponseAgent()
        escalation_agent = EscalationAgent()
        
        # Register with orchestrator
        orchestrator.register_agent(router_agent)
        orchestrator.register_agent(retrieval_agent)
        orchestrator.register_agent(response_agent)
        orchestrator.register_agent(escalation_agent)
        
        logger.info("All agents initialized and registered successfully")
        
        return {
            "router": router_agent,
            "retrieval": retrieval_agent,
            "response": response_agent,
            "escalation": escalation_agent,
            "orchestrator": orchestrator
        }
        
    except Exception as e:
        logger.error(f"Failed to initialize agents: {e}")
        raise


# Export the orchestrator and initialization function
__all__ = ["orchestrator", "initialize_agents"]
