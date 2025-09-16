"""
Response Agent - Generates empathetic customer responses using reasoning models.
Uses GPT-4o for high-quality response generation.
"""

import json
from typing import Dict, Any, List, Optional
from openai import AzureOpenAI

from src.agents.base import BaseAgent
from src.models import AgentType, AgentResponse, QueryType, ToolCall
from src.utils.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


class ResponseAgent(BaseAgent):
    """Agent responsible for generating customer responses."""
    
    def __init__(self):
        super().__init__(AgentType.RESPONSE, "response")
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
            self.logger.info("Response agent OpenAI client initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any] = None) -> AgentResponse:
        """Generate a customer response based on the query and retrieved information."""
        start_time = self._get_time()
        
        try:
            self._validate_input(input_data, ["query"])
            
            query = input_data["query"]
            conversation_id = input_data.get("conversation_id")
            router_result = input_data.get("router_result", {})
            retrieval_results = input_data.get("retrieval_results", [])
            
            # Extract query type and entities from router result
            query_type = router_result.get("metadata", {}).get("query_type", QueryType.GENERAL.value)
            entities = router_result.get("metadata", {}).get("entities", {})
            
            # Check if tools need to be called
            tool_calls = []
            if self._requires_tool_execution(query_type, entities):
                tool_calls = await self._execute_required_tools(query_type, entities, context)
            
            # Generate response using AI model
            response_content = await self._generate_response(
                query=query,
                query_type=query_type,
                entities=entities,
                retrieval_results=retrieval_results,
                tool_results=tool_calls,
                context=context
            )
            
            # Calculate confidence based on available information
            confidence = self._calculate_response_confidence(
                query_type=query_type,
                retrieval_results=retrieval_results,
                tool_results=tool_calls,
                response_content=response_content
            )
            
            # Generate reasoning explanation
            reasoning = self._generate_reasoning(query_type, retrieval_results, tool_calls)
            
            processing_time = (self._get_time() - start_time) * 1000
            
            return self._create_response(
                content=response_content,
                confidence=confidence,
                reasoning=reasoning,
                tool_calls=tool_calls,
                metadata={
                    "query_type": query_type,
                    "entities": entities,
                    "sources_used": len(retrieval_results),
                    "tools_called": len(tool_calls),
                    "response_type": "ai_generated"
                },
                processing_time_ms=processing_time
            )
            
        except Exception as e:
            processing_time = (self._get_time() - start_time) * 1000
            self.logger.error("Response agent processing failed", error=str(e))
            
            # Generate fallback response
            fallback_response = self._generate_fallback_response(input_data.get("query", ""))
            
            return self._create_response(
                content=fallback_response,
                confidence=0.3,
                reasoning=f"Response generation failed: {str(e)}",
                metadata={
                    "query_type": QueryType.GENERAL.value,
                    "entities": {},
                    "sources_used": 0,
                    "tools_called": 0,
                    "response_type": "fallback",
                    "error": True
                },
                processing_time_ms=processing_time
            )
    
    def _requires_tool_execution(self, query_type: str, entities: Dict[str, Any]) -> bool:
        """Determine if tool execution is required for this query."""
        tool_requiring_types = {
            QueryType.ORDER_STATUS.value: True,
            QueryType.BILLING.value: True,
            QueryType.RETURN_REFUND.value: True,
        }
        
        # Check if query type requires tools
        if tool_requiring_types.get(query_type, False):
            return True
        
        # Check if entities suggest tool usage (e.g., order number present)
        if entities.get("order_number"):
            return True
        
        return False
    
    async def _execute_required_tools(
        self, 
        query_type: str, 
        entities: Dict[str, Any], 
        context: Dict[str, Any] = None
    ) -> List[ToolCall]:
        """Execute tools required for this query type."""
        tool_calls = []
        
        try:
            if query_type == QueryType.ORDER_STATUS.value and entities.get("order_number"):
                tool_call = await self._call_tool("get_order_status", {
                    "order_number": entities["order_number"]
                })
                tool_calls.append(tool_call)
            
            elif query_type == QueryType.BILLING.value and entities.get("order_number"):
                tool_call = await self._call_tool("get_billing_info", {
                    "order_number": entities["order_number"]
                })
                tool_calls.append(tool_call)
            
            elif query_type == QueryType.RETURN_REFUND.value and entities.get("order_number"):
                tool_call = await self._call_tool("get_return_policy", {
                    "order_number": entities["order_number"]
                })
                tool_calls.append(tool_call)
        
        except Exception as e:
            self.logger.error(f"Tool execution failed: {e}")
        
        return tool_calls
    
    async def _execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Any:
        """Execute specific tools."""
        if tool_name == "get_order_status":
            return await self._get_order_status(parameters["order_number"])
        elif tool_name == "get_billing_info":
            return await self._get_billing_info(parameters["order_number"])
        elif tool_name == "get_return_policy":
            return await self._get_return_policy(parameters["order_number"])
        else:
            raise NotImplementedError(f"Tool {tool_name} not implemented")
    
    async def _get_order_status(self, order_number: str) -> Dict[str, Any]:
        """Mock tool: Get order status information."""
        # In production, this would call an actual order management system
        return {
            "order_number": order_number,
            "status": "shipped",
            "tracking_number": "1Z999AA1234567890",
            "estimated_delivery": "2024-01-15",
            "carrier": "UPS"
        }
    
    async def _get_billing_info(self, order_number: str) -> Dict[str, Any]:
        """Mock tool: Get billing information."""
        return {
            "order_number": order_number,
            "total_amount": "$99.99",
            "payment_method": "Credit Card ending in 1234",
            "billing_date": "2024-01-10",
            "status": "paid"
        }
    
    async def _get_return_policy(self, order_number: str) -> Dict[str, Any]:
        """Mock tool: Get return policy information."""
        return {
            "order_number": order_number,
            "return_window": "30 days",
            "return_eligible": True,
            "return_process": "Visit our returns page or contact customer service",
            "refund_method": "Original payment method"
        }
    
    async def _generate_response(
        self,
        query: str,
        query_type: str,
        entities: Dict[str, Any],
        retrieval_results: List[Dict[str, Any]],
        tool_results: List[ToolCall],
        context: Dict[str, Any] = None
    ) -> str:
        """Generate the AI response."""
        
        # Build context for the AI model
        system_prompt = self._get_response_system_prompt()
        user_prompt = self._create_response_prompt(
            query, query_type, entities, retrieval_results, tool_results, context
        )
        
        try:
            response = self.client.chat.completions.create(
                model=settings.reasoning_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=settings.temperature,
                max_tokens=settings.max_tokens,
                top_p=0.9
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            self.logger.error("AI response generation failed", error=str(e))
            return self._generate_fallback_response(query)
    
    def _get_response_system_prompt(self) -> str:
        """Get the system prompt for response generation."""
        return """You are a helpful and empathetic customer service agent for an e-commerce company. Your goal is to provide accurate, helpful, and friendly responses to customer inquiries.

Guidelines:
- Be empathetic and understanding
- Provide clear, actionable information
- Use the retrieved information and tool results to give accurate answers
- If you don't have enough information, ask clarifying questions
- Always maintain a professional but friendly tone
- Offer additional help when appropriate
- If there's an issue, acknowledge it and provide solutions

Response format:
- Start with a friendly greeting if it's a new conversation
- Address the customer's specific question
- Provide relevant details from the available information
- End with an offer to help further if needed

Keep responses concise but complete, typically 2-4 sentences unless more detail is specifically needed."""
    
    def _create_response_prompt(
        self,
        query: str,
        query_type: str,
        entities: Dict[str, Any],
        retrieval_results: List[Dict[str, Any]],
        tool_results: List[ToolCall],
        context: Dict[str, Any] = None
    ) -> str:
        """Create the user prompt for response generation."""
        
        prompt_parts = [
            f"Customer Query: {query}",
            f"Query Type: {query_type}"
        ]
        
        # Add entities if present
        if entities:
            prompt_parts.append(f"Extracted Information: {json.dumps(entities, indent=2)}")
        
        # Add retrieval results
        if retrieval_results:
            prompt_parts.append("Relevant Information from Knowledge Base:")
            for i, result in enumerate(retrieval_results[:3], 1):  # Top 3 results
                content = result.get("content", {})
                prompt_parts.append(f"{i}. {content.get('title', 'Untitled')}")
                prompt_parts.append(f"   {content.get('description', 'No description')}")
        
        # Add tool results
        if tool_results:
            prompt_parts.append("System Information:")
            for tool_call in tool_results:
                if tool_call.success and tool_call.result:
                    prompt_parts.append(f"- {tool_call.tool_name}: {json.dumps(tool_call.result, indent=2)}")
        
        # Add conversation context
        if context and context.get("conversation_history"):
            recent_messages = context["conversation_history"][-2:]
            if recent_messages:
                prompt_parts.append("Recent Conversation:")
                for msg in recent_messages:
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    prompt_parts.append(f"{role}: {content}")
        
        prompt_parts.append("\nPlease provide a helpful response to the customer:")
        
        return "\n\n".join(prompt_parts)
    
    def _calculate_response_confidence(
        self,
        query_type: str,
        retrieval_results: List[Dict[str, Any]],
        tool_results: List[ToolCall],
        response_content: str
    ) -> float:
        """Calculate confidence in the generated response."""
        confidence_factors = []
        
        # Base confidence for different query types
        type_confidence = {
            QueryType.ORDER_STATUS.value: 0.8 if tool_results else 0.4,
            QueryType.PRODUCT_INQUIRY.value: 0.7 if retrieval_results else 0.3,
            QueryType.TECHNICAL_SUPPORT.value: 0.6 if retrieval_results else 0.2,
            QueryType.BILLING.value: 0.8 if tool_results else 0.3,
            QueryType.RETURN_REFUND.value: 0.7 if retrieval_results else 0.4,
            QueryType.GENERAL.value: 0.6
        }
        
        confidence_factors.append(type_confidence.get(query_type, 0.5))
        
        # Boost confidence for successful tool calls
        if tool_results:
            successful_tools = sum(1 for tool in tool_results if tool.success)
            tool_confidence = min(0.3, successful_tools * 0.15)
            confidence_factors.append(tool_confidence)
        
        # Boost confidence for relevant retrieval results
        if retrieval_results:
            avg_relevance = sum(r.get("relevance", 0) for r in retrieval_results) / len(retrieval_results)
            retrieval_confidence = avg_relevance * 0.2
            confidence_factors.append(retrieval_confidence)
        
        # Check response quality indicators
        response_quality = self._assess_response_quality(response_content)
        confidence_factors.append(response_quality * 0.2)
        
        # Calculate weighted average
        total_confidence = sum(confidence_factors)
        return min(1.0, total_confidence)
    
    def _assess_response_quality(self, response: str) -> float:
        """Assess the quality of the generated response."""
        quality_score = 0.5  # Base score
        
        # Check length (not too short, not too long)
        if 50 <= len(response) <= 500:
            quality_score += 0.2
        
        # Check for helpful phrases
        helpful_phrases = ["happy to help", "let me", "you can", "please", "sorry"]
        if any(phrase in response.lower() for phrase in helpful_phrases):
            quality_score += 0.1
        
        # Check for specific information (numbers, dates, etc.)
        import re
        if re.search(r'\d+', response):
            quality_score += 0.1
        
        # Check for action items or next steps
        action_words = ["visit", "contact", "call", "email", "click", "go to"]
        if any(word in response.lower() for word in action_words):
            quality_score += 0.1
        
        return min(1.0, quality_score)
    
    def _generate_reasoning(
        self,
        query_type: str,
        retrieval_results: List[Dict[str, Any]],
        tool_calls: List[ToolCall]
    ) -> str:
        """Generate reasoning explanation for the response."""
        reasoning_parts = [f"Generated response for {query_type} query"]
        
        if retrieval_results:
            reasoning_parts.append(f"Used {len(retrieval_results)} knowledge base articles")
        
        if tool_calls:
            successful_tools = [tool.tool_name for tool in tool_calls if tool.success]
            if successful_tools:
                reasoning_parts.append(f"Executed tools: {', '.join(successful_tools)}")
        
        return ". ".join(reasoning_parts)
    
    def _generate_fallback_response(self, query: str) -> str:
        """Generate a fallback response when AI generation fails."""
        return (
            "Thank you for contacting us. I'm experiencing some technical difficulties "
            "right now, but I want to help you with your inquiry. Could you please "
            "try rephrasing your question, or feel free to contact our support team "
            "directly for immediate assistance?"
        )
    
    def _get_time(self) -> float:
        """Get current time for timing calculations."""
        import time
        return time.time()
