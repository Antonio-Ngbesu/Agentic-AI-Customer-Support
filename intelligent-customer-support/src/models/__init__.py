"""
Data models for the Customer Support Agent System.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field
from enum import Enum


class QueryType(str, Enum):
    """Types of customer queries."""
    ORDER_STATUS = "order_status"
    PRODUCT_INQUIRY = "product_inquiry"
    TECHNICAL_SUPPORT = "technical_support"
    BILLING = "billing"
    RETURN_REFUND = "return_refund"
    GENERAL = "general"
    ESCALATION = "escalation"


class ConversationStatus(str, Enum):
    """Status of a customer conversation."""
    ACTIVE = "active"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    CLOSED = "closed"


class AgentType(str, Enum):
    """Types of agents in the system."""
    ROUTER = "router"
    RETRIEVAL = "retrieval"
    RESPONSE = "response"
    ESCALATION = "escalation"


class Message(BaseModel):
    """Represents a message in a conversation."""
    id: str = Field(..., description="Unique message identifier")
    conversation_id: str = Field(..., description="Associated conversation ID")
    sender: Literal["user", "agent"] = Field(..., description="Message sender type")
    content: str = Field(..., description="Message content")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class QueryClassification(BaseModel):
    """Result of query classification by the router agent."""
    query_type: QueryType = Field(..., description="Classified query type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence")
    intent: Optional[str] = Field(None, description="Specific intent within the query type")
    entities: Dict[str, Any] = Field(default_factory=dict, description="Extracted entities")


class RetrievalResult(BaseModel):
    """Result from the retrieval agent."""
    documents: List[Dict[str, Any]] = Field(default_factory=list)
    total_results: int = Field(default=0)
    search_query: str = Field(..., description="The search query used")
    confidence_scores: List[float] = Field(default_factory=list)


class AgentResponse(BaseModel):
    """Response from an agent."""
    agent_type: AgentType = Field(..., description="Type of agent that generated the response")
    content: str = Field(..., description="Response content")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Response confidence")
    reasoning: Optional[str] = Field(None, description="Agent reasoning process")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")


class Conversation(BaseModel):
    """Represents a customer conversation."""
    id: str = Field(..., description="Unique conversation identifier")
    customer_id: Optional[str] = Field(None, description="Customer identifier")
    session_id: str = Field(..., description="Session identifier")
    status: ConversationStatus = Field(default=ConversationStatus.ACTIVE)
    query_type: Optional[QueryType] = Field(None, description="Primary query type")
    messages: List[Message] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = Field(None)
    escalated_at: Optional[datetime] = Field(None)
    escalation_reason: Optional[str] = Field(None)
    satisfaction_score: Optional[int] = Field(None, ge=1, le=5)
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CustomerQuery(BaseModel):
    """Incoming customer query."""
    content: str = Field(..., min_length=1, max_length=2000, description="Query content")
    conversation_id: Optional[str] = Field(None, description="Existing conversation ID")
    customer_id: Optional[str] = Field(None, description="Customer identifier")
    session_id: str = Field(..., description="Session identifier")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")


class SystemResponse(BaseModel):
    """System response to customer query."""
    conversation_id: str = Field(..., description="Conversation identifier")
    response: str = Field(..., description="Response content")
    status: ConversationStatus = Field(..., description="Conversation status")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Response confidence")
    escalated: bool = Field(default=False, description="Whether the query was escalated")
    escalation_reason: Optional[str] = Field(None, description="Reason for escalation")
    processing_time_ms: float = Field(..., description="Total processing time")
    agent_chain: List[AgentType] = Field(default_factory=list, description="Agents involved")
    suggested_actions: List[str] = Field(default_factory=list)


class HealthCheck(BaseModel):
    """Health check response."""
    status: Literal["healthy", "unhealthy"] = Field(..., description="Health status")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(..., description="Application version")
    environment: str = Field(..., description="Environment name")
    dependencies: Dict[str, str] = Field(default_factory=dict, description="Dependency statuses")


class MetricsResponse(BaseModel):
    """Metrics response for monitoring."""
    total_conversations: int = Field(default=0)
    active_conversations: int = Field(default=0)
    escalated_conversations: int = Field(default=0)
    average_response_time_ms: float = Field(default=0.0)
    accuracy_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    uptime_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class EscalationRequest(BaseModel):
    """Request for human escalation."""
    conversation_id: str = Field(..., description="Conversation to escalate")
    reason: str = Field(..., description="Reason for escalation")
    priority: Literal["low", "medium", "high", "urgent"] = Field(default="medium")
    customer_info: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    assigned_agent: Optional[str] = Field(None, description="Assigned human agent")


class ToolCall(BaseModel):
    """Represents a tool call made by an agent."""
    tool_name: str = Field(..., description="Name of the tool called")
    parameters: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Any] = Field(None, description="Tool execution result")
    success: bool = Field(default=True)
    error_message: Optional[str] = Field(None)
    execution_time_ms: float = Field(..., description="Tool execution time")
