"""
Router Agent - Classifies and routes customer queries to appropriate handlers.
Uses a lightweight model (Phi-3) for fast classification.
"""

import json
import re
from typing import Dict, Any, Optional
from openai import AzureOpenAI

from src.agents.base import BaseAgent
from src.models import AgentType, AgentResponse, QueryType
from src.utils.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


class RouterAgent(BaseAgent):
    """Agent responsible for classifying and routing customer queries."""
    
    def __init__(self):
        super().__init__(AgentType.ROUTER, "router")
        self.client = None
        self._setup_client()
    
    def _setup_client(self) -> None:
        """Initialize the Azure OpenAI client."""
        try:
            self.client = AzureOpenAI(
                api_key=settings.azure_ai_key,
                api_version="2024-02-15-preview",
                azure_endpoint=settings.azure_ai_endpoint
            )
            self.logger.info("Router agent OpenAI client initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any] = None) -> AgentResponse:
        """Classify the customer query and determine routing."""
        start_time = self._get_time()
        
        try:
            self._validate_input(input_data, ["query"])
            
            query = input_data["query"]
            conversation_id = input_data.get("conversation_id")
            
            # Get conversation context if available
            conversation_context = await self._get_conversation_context(conversation_id) if conversation_id else None
            
            # Classify the query
            classification_result = await self._classify_query(query, conversation_context)
            
            # Extract entities and intent
            entities = await self._extract_entities(query, classification_result["query_type"])
            
            # Determine confidence and next steps
            confidence = classification_result["confidence"]
            reasoning = classification_result["reasoning"]
            
            response_content = f"Query classified as: {classification_result['query_type']}"
            
            processing_time = (self._get_time() - start_time) * 1000
            
            return self._create_response(
                content=response_content,
                confidence=confidence,
                reasoning=reasoning,
                metadata={
                    "query_type": classification_result["query_type"],
                    "intent": classification_result.get("intent"),
                    "entities": entities,
                    "routing_decision": classification_result.get("routing_decision"),
                    "needs_retrieval": classification_result.get("needs_retrieval", True),
                    "urgency": classification_result.get("urgency", "medium")
                },
                processing_time_ms=processing_time
            )
            
        except Exception as e:
            processing_time = (self._get_time() - start_time) * 1000
            self.logger.error("Router agent processing failed", error=str(e))
            
            # Fallback classification
            return self._create_response(
                content="Query classified as general inquiry",
                confidence=0.3,
                reasoning=f"Classification failed: {str(e)}",
                metadata={
                    "query_type": QueryType.GENERAL.value,
                    "intent": "unknown",
                    "entities": {},
                    "routing_decision": "response_agent",
                    "needs_retrieval": True,
                    "urgency": "medium",
                    "error": True
                },
                processing_time_ms=processing_time
            )
    
    async def _classify_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Classify the query using AI model."""
        
        # Create classification prompt
        system_prompt = self._get_classification_system_prompt()
        user_prompt = self._create_classification_prompt(query, context)
        
        try:
            response = self.client.chat.completions.create(
                model=settings.router_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,  # Low temperature for consistent classification
                max_tokens=500,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Validate and normalize the result
            return self._validate_classification_result(result)
            
        except Exception as e:
            self.logger.error("AI classification failed", error=str(e))
            return self._fallback_classification(query)
    
    def _get_classification_system_prompt(self) -> str:
        """Get the system prompt for query classification."""
        return """You are a customer service query classifier. Analyze customer queries and classify them into appropriate categories.

Available categories:
- order_status: Questions about existing orders, shipping, delivery
- product_inquiry: Questions about products, features, specifications, availability
- technical_support: Technical issues, troubleshooting, how-to questions
- billing: Payment issues, billing questions, refunds
- return_refund: Returns, exchanges, refund requests
- general: General questions, compliments, complaints
- escalation: Complex issues requiring human intervention

Return a JSON response with:
{
    "query_type": "category_name",
    "confidence": 0.95,
    "intent": "specific intent within category",
    "reasoning": "brief explanation of classification",
    "routing_decision": "agent or service to handle",
    "needs_retrieval": true/false,
    "urgency": "low/medium/high"
}

Be precise and confident in your classification."""
    
    def _create_classification_prompt(self, query: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Create the user prompt for classification."""
        prompt = f"Classify this customer query: '{query}'"
        
        if context and context.get("conversation_history"):
            recent_messages = context["conversation_history"][-3:]  # Last 3 messages for context
            history_text = "\n".join([f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in recent_messages])
            prompt += f"\n\nConversation context:\n{history_text}"
        
        return prompt
    
    def _validate_classification_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and normalize classification result."""
        # Ensure query_type is valid
        query_type = result.get("query_type", "general")
        valid_types = [qt.value for qt in QueryType]
        
        if query_type not in valid_types:
            query_type = "general"
        
        # Ensure confidence is within bounds
        confidence = max(0.0, min(1.0, result.get("confidence", 0.5)))
        
        # Set defaults for missing fields
        return {
            "query_type": query_type,
            "confidence": confidence,
            "intent": result.get("intent", "unspecified"),
            "reasoning": result.get("reasoning", "AI classification"),
            "routing_decision": result.get("routing_decision", "response_agent"),
            "needs_retrieval": result.get("needs_retrieval", True),
            "urgency": result.get("urgency", "medium")
        }
    
    def _fallback_classification(self, query: str) -> Dict[str, Any]:
        """Fallback classification using rule-based approach."""
        query_lower = query.lower()
        
        # Simple keyword-based classification
        if any(word in query_lower for word in ["order", "shipping", "delivery", "track", "status"]):
            return {
                "query_type": QueryType.ORDER_STATUS.value,
                "confidence": 0.6,
                "intent": "order_inquiry",
                "reasoning": "Rule-based classification: order-related keywords",
                "routing_decision": "response_agent",
                "needs_retrieval": True,
                "urgency": "medium"
            }
        elif any(word in query_lower for word in ["product", "item", "price", "available", "stock"]):
            return {
                "query_type": QueryType.PRODUCT_INQUIRY.value,
                "confidence": 0.6,
                "intent": "product_question",
                "reasoning": "Rule-based classification: product-related keywords",
                "routing_decision": "response_agent",
                "needs_retrieval": True,
                "urgency": "low"
            }
        elif any(word in query_lower for word in ["refund", "return", "exchange", "cancel"]):
            return {
                "query_type": QueryType.RETURN_REFUND.value,
                "confidence": 0.6,
                "intent": "return_request",
                "reasoning": "Rule-based classification: return-related keywords",
                "routing_decision": "response_agent",
                "needs_retrieval": True,
                "urgency": "high"
            }
        elif any(word in query_lower for word in ["bill", "payment", "charge", "invoice"]):
            return {
                "query_type": QueryType.BILLING.value,
                "confidence": 0.6,
                "intent": "billing_question",
                "reasoning": "Rule-based classification: billing-related keywords",
                "routing_decision": "response_agent",
                "needs_retrieval": True,
                "urgency": "medium"
            }
        elif any(word in query_lower for word in ["help", "how", "problem", "issue", "broken", "error"]):
            return {
                "query_type": QueryType.TECHNICAL_SUPPORT.value,
                "confidence": 0.6,
                "intent": "technical_issue",
                "reasoning": "Rule-based classification: technical support keywords",
                "routing_decision": "response_agent",
                "needs_retrieval": True,
                "urgency": "medium"
            }
        else:
            return {
                "query_type": QueryType.GENERAL.value,
                "confidence": 0.4,
                "intent": "general_inquiry",
                "reasoning": "Rule-based classification: fallback to general",
                "routing_decision": "response_agent",
                "needs_retrieval": False,
                "urgency": "low"
            }
    
    async def _extract_entities(self, query: str, query_type: str) -> Dict[str, Any]:
        """Extract entities from the query based on type."""
        entities = {}
        
        # Order number extraction
        order_pattern = r'(?:order|#)\s*([A-Z0-9]{6,})'
        order_match = re.search(order_pattern, query, re.IGNORECASE)
        if order_match:
            entities["order_number"] = order_match.group(1)
        
        # Email extraction
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        email_match = re.search(email_pattern, query)
        if email_match:
            entities["email"] = email_match.group(0)
        
        # Phone number extraction (simple pattern)
        phone_pattern = r'(\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4})'
        phone_match = re.search(phone_pattern, query)
        if phone_match:
            entities["phone"] = phone_match.group(1)
        
        # Product name extraction (if product inquiry)
        if query_type == QueryType.PRODUCT_INQUIRY.value:
            # This would be enhanced with a product catalog
            entities["mentioned_products"] = self._extract_product_mentions(query)
        
        return entities
    
    def _extract_product_mentions(self, query: str) -> list:
        """Extract potential product mentions from query."""
        # This is a simplified version - in production, you'd use NER or product catalog matching
        common_products = ["laptop", "phone", "tablet", "headphones", "keyboard", "mouse", "monitor"]
        mentioned = []
        
        query_lower = query.lower()
        for product in common_products:
            if product in query_lower:
                mentioned.append(product)
        
        return mentioned
    
    async def _get_conversation_context(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation context from storage."""
        try:
            from src.services.azure_services import cosmos_service
            conversation = await cosmos_service.get_conversation(conversation_id)
            return conversation
        except Exception as e:
            self.logger.warning(f"Failed to get conversation context: {e}")
            return None
    
    def _get_time(self) -> float:
        """Get current time for timing calculations."""
        import time
        return time.time()
