"""
FastAPI backend for the Customer Support Agent System.
"""

import uuid
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import structlog

from src.models import (
    CustomerQuery, SystemResponse, HealthCheck, MetricsResponse,
    Conversation, ConversationStatus, Message
)
from src.agents import orchestrator, initialize_agents
from src.services import initialize_services
from src.utils.config import settings
from src.utils.logging import setup_logging, get_logger, log_agent_interaction

# Setup logging
setup_logging()
logger = get_logger(__name__)

# Global state
app_state = {
    "start_time": datetime.utcnow(),
    "request_count": 0,
    "error_count": 0,
    "conversation_count": 0
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Customer Support Agent System")
    
    try:
        # Initialize services
        await initialize_services()
        
        # Initialize agents
        initialize_agents()
        
        logger.info("Application startup completed successfully")
        
    except Exception as e:
        logger.error(f"Application startup failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Customer Support Agent System")


# Create FastAPI app
app = FastAPI(
    title="Intelligent Customer Support Agent System",
    description="A production-ready agentic AI solution for automated customer support",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "*.azurewebsites.net"]
)


# Middleware for request tracking
@app.middleware("http")
async def track_requests(request, call_next):
    """Track requests for monitoring."""
    start_time = time.time()
    app_state["request_count"] += 1
    
    try:
        response = await call_next(request)
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(
            "Request processed",
            method=request.method,
            url=str(request.url),
            status_code=response.status_code,
            processing_time_ms=processing_time
        )
        
        return response
        
    except Exception as e:
        app_state["error_count"] += 1
        processing_time = (time.time() - start_time) * 1000
        
        logger.error(
            "Request failed",
            method=request.method,
            url=str(request.url),
            error=str(e),
            processing_time_ms=processing_time
        )
        
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error", "message": str(e)}
        )


# Health check endpoint
@app.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint."""
    try:
        # Check agent status
        agent_status = orchestrator.get_agent_status()
        
        # Check if required agents are registered
        required_agents = ["router", "retrieval", "response", "escalation"]
        registered_agents = agent_status.get("registered_agents", [])
        
        healthy = all(agent in registered_agents for agent in required_agents)
        
        return HealthCheck(
            status="healthy" if healthy else "unhealthy",
            version="1.0.0",
            environment=settings.environment.value,
            dependencies={
                "agents": "healthy" if healthy else "unhealthy",
                "azure_services": "configured"  # Would check actual connections in production
            }
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthCheck(
            status="unhealthy",
            version="1.0.0",
            environment=settings.environment.value,
            dependencies={"error": str(e)}
        )


# Metrics endpoint
@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Get application metrics."""
    try:
        uptime_seconds = (datetime.utcnow() - app_state["start_time"]).total_seconds()
        uptime_percentage = 100.0 if uptime_seconds > 0 else 0.0
        
        # Calculate average response time (simplified)
        avg_response_time = 2500.0  # Mock value
        
        # Calculate accuracy rate (would come from evaluations in production)
        accuracy_rate = 0.92  # Mock value
        
        return MetricsResponse(
            total_conversations=app_state["conversation_count"],
            active_conversations=0,  # Would query database in production
            escalated_conversations=0,  # Would query database in production
            average_response_time_ms=avg_response_time,
            accuracy_rate=accuracy_rate,
            uptime_percentage=uptime_percentage
        )
        
    except Exception as e:
        logger.error(f"Metrics retrieval failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve metrics")


# Main query processing endpoint
@app.post("/query", response_model=SystemResponse)
async def process_query(
    query: CustomerQuery,
    background_tasks: BackgroundTasks
) -> SystemResponse:
    """Process a customer query through the agent system."""
    start_time = time.time()
    
    try:
        # Generate conversation ID if not provided
        conversation_id = query.conversation_id or str(uuid.uuid4())
        
        # Log the incoming query
        logger.info(
            "Query received",
            conversation_id=conversation_id,
            query_length=len(query.content),
            customer_id=query.customer_id,
            session_id=query.session_id
        )
        
        # Process through agent orchestrator
        agent_response = await orchestrator.process_query(
            query=query.content,
            conversation_id=conversation_id,
            context=query.context
        )
        
        # Determine conversation status
        if agent_response.metadata.get("escalated", False):
            status = ConversationStatus.ESCALATED
        else:
            status = ConversationStatus.ACTIVE
        
        # Calculate processing time
        processing_time = (time.time() - start_time) * 1000
        
        # Create system response
        system_response = SystemResponse(
            conversation_id=conversation_id,
            response=agent_response.content,
            status=status,
            confidence=agent_response.confidence,
            escalated=agent_response.metadata.get("escalated", False),
            escalation_reason=agent_response.metadata.get("escalation_reason"),
            processing_time_ms=processing_time,
            agent_chain=agent_response.metadata.get("agent_chain", []),
            suggested_actions=agent_response.metadata.get("suggested_actions", [])
        )
        
        # Store conversation in background
        background_tasks.add_task(
            store_conversation,
            conversation_id,
            query,
            system_response
        )
        
        # Update metrics
        app_state["conversation_count"] += 1
        
        return system_response
        
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        app_state["error_count"] += 1
        
        logger.error(
            "Query processing failed",
            conversation_id=query.conversation_id,
            error=str(e),
            processing_time_ms=processing_time
        )
        
        # Return error response
        return SystemResponse(
            conversation_id=conversation_id,
            response="I apologize, but I'm experiencing technical difficulties. Please try again later.",
            status=ConversationStatus.ACTIVE,
            confidence=0.0,
            escalated=True,
            escalation_reason="System error",
            processing_time_ms=processing_time,
            agent_chain=[],
            suggested_actions=["Try again later", "Contact support directly"]
        )


# Conversation history endpoint
@app.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str) -> Dict[str, Any]:
    """Get conversation history."""
    try:
        from src.services.azure_services import cosmos_service
        
        conversation = await cosmos_service.get_conversation(conversation_id)
        
        if not conversation:
            raise HTTPException(
                status_code=404,
                detail=f"Conversation {conversation_id} not found"
            )
        
        return conversation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get conversation: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve conversation")


# List conversations endpoint
@app.get("/conversations")
async def list_conversations(
    limit: int = 10,
    offset: int = 0,
    status: Optional[ConversationStatus] = None
) -> Dict[str, Any]:
    """List conversations with pagination."""
    try:
        from src.services.azure_services import cosmos_service
        
        # Build query
        query = "SELECT * FROM c"
        parameters = []
        
        if status:
            query += " WHERE c.status = @status"
            parameters.append({"name": "@status", "value": status.value})
        
        query += f" ORDER BY c.created_at DESC OFFSET {offset} LIMIT {limit}"
        
        conversations = await cosmos_service.query_conversations(query, parameters)
        
        return {
            "conversations": conversations,
            "total": len(conversations),
            "limit": limit,
            "offset": offset
        }
        
    except Exception as e:
        logger.error(f"Failed to list conversations: {e}")
        raise HTTPException(status_code=500, detail="Failed to list conversations")


# Agent status endpoint
@app.get("/agents/status")
async def get_agent_status() -> Dict[str, Any]:
    """Get status of all agents."""
    try:
        return orchestrator.get_agent_status()
    except Exception as e:
        logger.error(f"Failed to get agent status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get agent status")


# Background task to store conversation
async def store_conversation(
    conversation_id: str,
    query: CustomerQuery,
    response: SystemResponse
) -> None:
    """Store conversation data in Cosmos DB."""
    try:
        from src.services.azure_services import cosmos_service
        
        # Check if conversation exists
        existing_conversation = await cosmos_service.get_conversation(conversation_id)
        
        if existing_conversation:
            # Update existing conversation
            new_message = Message(
                id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                sender="user",
                content=query.content
            )
            
            response_message = Message(
                id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                sender="agent", 
                content=response.response
            )
            
            existing_conversation["messages"].extend([
                new_message.dict(),
                response_message.dict()
            ])
            existing_conversation["updated_at"] = datetime.utcnow().isoformat()
            existing_conversation["status"] = response.status.value
            
            if response.escalated:
                existing_conversation["escalated_at"] = datetime.utcnow().isoformat()
                existing_conversation["escalation_reason"] = response.escalation_reason
            
            await cosmos_service.update_conversation(conversation_id, existing_conversation)
            
        else:
            # Create new conversation
            user_message = Message(
                id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                sender="user",
                content=query.content
            )
            
            agent_message = Message(
                id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                sender="agent",
                content=response.response
            )
            
            conversation = Conversation(
                id=conversation_id,
                customer_id=query.customer_id,
                session_id=query.session_id,
                status=response.status,
                messages=[user_message, agent_message],
                metadata={
                    "agent_chain": response.agent_chain,
                    "processing_time_ms": response.processing_time_ms,
                    "confidence": response.confidence
                }
            )
            
            if response.escalated:
                conversation.escalated_at = datetime.utcnow()
                conversation.escalation_reason = response.escalation_reason
            
            await cosmos_service.create_conversation(conversation.dict())
        
        logger.info("Conversation stored", conversation_id=conversation_id)
        
    except Exception as e:
        logger.error(f"Failed to store conversation: {e}")


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Intelligent Customer Support Agent System",
        "version": "1.0.0",
        "description": "A production-ready agentic AI solution for automated customer support",
        "docs_url": "/docs",
        "health_url": "/health",
        "metrics_url": "/metrics"
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment.value == "development"
    )
