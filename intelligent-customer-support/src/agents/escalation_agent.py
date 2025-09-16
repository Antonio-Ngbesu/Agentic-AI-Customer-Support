"""
Escalation Agent - Detects when queries need human intervention and manages escalations.
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from openai import AzureOpenAI

from src.agents.base import BaseAgent
from src.models import AgentType, AgentResponse, QueryType, EscalationRequest
from src.utils.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


class EscalationAgent(BaseAgent):
    """Agent responsible for detecting and managing escalations to human support."""
    
    def __init__(self):
        super().__init__(AgentType.ESCALATION, "escalation")
        self.client = None
        self._setup_client()
        
        # Escalation thresholds
        self.confidence_threshold = 0.7
        self.complexity_threshold = 0.8
        self.escalation_keywords = [
            "manager", "supervisor", "complaint", "disappointed", "angry",
            "unacceptable", "terrible", "worst", "never again", "legal action",
            "lawsuit", "attorney", "refund immediately", "cancel everything"
        ]
    
    def _setup_client(self) -> None:
        """Initialize the Azure OpenAI client."""
        try:
            self.client = AzureOpenAI(
                api_key=settings.azure_ai_key,
                api_version="2024-02-15-preview",
                azure_endpoint=settings.azure_ai_endpoint
            )
            self.logger.info("Escalation agent OpenAI client initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any] = None) -> AgentResponse:
        """Analyze if escalation is needed and handle the escalation process."""
        start_time = self._get_time()
        
        try:
            self._validate_input(input_data, ["query", "response"])
            
            query = input_data["query"]
            conversation_id = input_data.get("conversation_id")
            response_data = input_data["response"]
            response_confidence = input_data.get("confidence", response_data.get("confidence", 1.0))
            
            # Analyze escalation need
            escalation_analysis = await self._analyze_escalation_need(
                query=query,
                response_confidence=response_confidence,
                response_content=response_data.get("content", ""),
                context=context
            )
            
            escalated = False
            escalation_reason = None
            
            if escalation_analysis["should_escalate"]:
                # Create escalation request
                escalation_request = await self._create_escalation_request(
                    conversation_id=conversation_id,
                    query=query,
                    analysis=escalation_analysis,
                    context=context
                )
                
                # Send escalation (mock implementation)
                escalation_result = await self._send_escalation(escalation_request)
                
                escalated = True
                escalation_reason = escalation_analysis["reason"]
                
                response_content = self._generate_escalation_response(escalation_analysis)
            else:
                response_content = "No escalation required. The response appears adequate."
            
            processing_time = (self._get_time() - start_time) * 1000
            
            return self._create_response(
                content=response_content,
                confidence=escalation_analysis["confidence"],
                reasoning=escalation_analysis["reasoning"],
                metadata={
                    "escalated": escalated,
                    "escalation_reason": escalation_reason,
                    "escalation_score": escalation_analysis["escalation_score"],
                    "factors": escalation_analysis["factors"],
                    "priority": escalation_analysis.get("priority", "medium")
                },
                processing_time_ms=processing_time
            )
            
        except Exception as e:
            processing_time = (self._get_time() - start_time) * 1000
            self.logger.error("Escalation agent processing failed", error=str(e))
            
            return self._create_response(
                content="Unable to process escalation analysis",
                confidence=0.0,
                reasoning=f"Escalation analysis failed: {str(e)}",
                metadata={
                    "escalated": False,
                    "escalation_reason": None,
                    "error": True
                },
                processing_time_ms=processing_time
            )
    
    async def _analyze_escalation_need(
        self,
        query: str,
        response_confidence: float,
        response_content: str,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Analyze whether escalation is needed."""
        
        escalation_factors = []
        escalation_score = 0.0
        
        # Factor 1: Low confidence response
        if response_confidence < self.confidence_threshold:
            factor_score = (self.confidence_threshold - response_confidence) * 2
            escalation_factors.append({
                "factor": "low_confidence",
                "score": factor_score,
                "description": f"Response confidence ({response_confidence:.2f}) below threshold"
            })
            escalation_score += factor_score
        
        # Factor 2: Emotional indicators in query
        emotion_score = await self._analyze_emotional_intensity(query)
        if emotion_score > 0.3:
            escalation_factors.append({
                "factor": "emotional_intensity",
                "score": emotion_score,
                "description": f"High emotional intensity detected ({emotion_score:.2f})"
            })
            escalation_score += emotion_score
        
        # Factor 3: Explicit escalation keywords
        keyword_score = self._check_escalation_keywords(query)
        if keyword_score > 0:
            escalation_factors.append({
                "factor": "escalation_keywords",
                "score": keyword_score,
                "description": f"Escalation keywords detected"
            })
            escalation_score += keyword_score
        
        # Factor 4: Complex query analysis
        complexity_score = await self._analyze_query_complexity(query)
        if complexity_score > self.complexity_threshold:
            escalation_factors.append({
                "factor": "query_complexity",
                "score": complexity_score - self.complexity_threshold,
                "description": f"High query complexity ({complexity_score:.2f})"
            })
            escalation_score += (complexity_score - self.complexity_threshold)
        
        # Factor 5: Conversation history (repeated issues)
        if context and context.get("conversation_history"):
            repeat_score = self._analyze_repeat_issues(context["conversation_history"])
            if repeat_score > 0:
                escalation_factors.append({
                    "factor": "repeat_issues",
                    "score": repeat_score,
                    "description": "Customer has repeated issues"
                })
                escalation_score += repeat_score
        
        # Factor 6: High-value customer (mock implementation)
        customer_value_score = self._assess_customer_value(context)
        if customer_value_score > 0:
            escalation_factors.append({
                "factor": "customer_value",
                "score": customer_value_score,
                "description": "High-value customer"
            })
            escalation_score += customer_value_score
        
        # Determine if escalation is needed
        escalation_threshold = 0.5
        should_escalate = escalation_score >= escalation_threshold
        
        # Determine priority
        priority = self._determine_priority(escalation_score, escalation_factors)
        
        # Generate primary reason
        primary_reason = self._get_primary_escalation_reason(escalation_factors)
        
        return {
            "should_escalate": should_escalate,
            "escalation_score": min(1.0, escalation_score),
            "confidence": 0.9 if escalation_factors else 0.95,
            "factors": escalation_factors,
            "reason": primary_reason,
            "priority": priority,
            "reasoning": f"Escalation score: {escalation_score:.2f}, Threshold: {escalation_threshold}"
        }
    
    async def _analyze_emotional_intensity(self, query: str) -> float:
        """Analyze emotional intensity in the customer query."""
        try:
            # Use AI to analyze emotional content
            emotion_prompt = f"""Analyze the emotional intensity of this customer message on a scale of 0.0 to 1.0:
            
"{query}"

Consider:
- Frustration or anger level
- Urgency indicators  
- Dissatisfaction expressions
- Tone and language

Return only a number between 0.0 and 1.0 representing emotional intensity."""

            response = self.client.chat.completions.create(
                model=settings.router_model,  # Use lighter model for this task
                messages=[{"role": "user", "content": emotion_prompt}],
                temperature=0.1,
                max_tokens=10
            )
            
            # Extract numeric score
            import re
            score_text = response.choices[0].message.content.strip()
            score_match = re.search(r'0\.\d+|1\.0|0', score_text)
            
            if score_match:
                return float(score_match.group())
            else:
                return self._fallback_emotion_analysis(query)
                
        except Exception as e:
            self.logger.warning(f"AI emotion analysis failed: {e}")
            return self._fallback_emotion_analysis(query)
    
    def _fallback_emotion_analysis(self, query: str) -> float:
        """Fallback emotion analysis using keyword matching."""
        query_lower = query.lower()
        
        # High intensity words
        high_intensity = ["furious", "outraged", "disgusted", "livid", "irate", "appalled"]
        medium_intensity = ["angry", "frustrated", "disappointed", "upset", "annoyed", "mad"]
        low_intensity = ["concerned", "confused", "worried", "unsure", "bothered"]
        
        # Negative indicators
        negative_words = ["terrible", "awful", "horrible", "worst", "hate", "disgusting"]
        
        # Urgency indicators
        urgent_words = ["immediately", "urgent", "asap", "right now", "emergency"]
        
        score = 0.0
        
        # Check intensity words
        for word in high_intensity:
            if word in query_lower:
                score += 0.8
        
        for word in medium_intensity:
            if word in query_lower:
                score += 0.5
        
        for word in low_intensity:
            if word in query_lower:
                score += 0.2
        
        # Check negative words
        for word in negative_words:
            if word in query_lower:
                score += 0.3
        
        # Check urgency
        for word in urgent_words:
            if word in query_lower:
                score += 0.2
        
        # Check for caps (shouting)
        caps_ratio = sum(1 for c in query if c.isupper()) / len(query) if query else 0
        if caps_ratio > 0.3:
            score += 0.3
        
        # Check for multiple exclamation marks
        if "!!" in query:
            score += 0.2
        
        return min(1.0, score)
    
    def _check_escalation_keywords(self, query: str) -> float:
        """Check for explicit escalation keywords."""
        query_lower = query.lower()
        
        found_keywords = []
        for keyword in self.escalation_keywords:
            if keyword in query_lower:
                found_keywords.append(keyword)
        
        # Score based on number and type of keywords
        if not found_keywords:
            return 0.0
        
        # Higher scores for more severe keywords
        severe_keywords = ["legal action", "lawsuit", "attorney", "manager", "supervisor"]
        moderate_keywords = ["complaint", "unacceptable", "cancel everything"]
        
        severe_count = sum(1 for kw in found_keywords if kw in severe_keywords)
        moderate_count = sum(1 for kw in found_keywords if kw in moderate_keywords)
        
        score = (severe_count * 0.8) + (moderate_count * 0.4) + (len(found_keywords) * 0.1)
        
        return min(1.0, score)
    
    async def _analyze_query_complexity(self, query: str) -> float:
        """Analyze the complexity of the customer query."""
        complexity_indicators = 0.0
        
        # Length factor
        if len(query) > 200:
            complexity_indicators += 0.2
        elif len(query) > 500:
            complexity_indicators += 0.4
        
        # Multiple questions
        question_count = query.count('?')
        if question_count > 2:
            complexity_indicators += 0.3
        
        # Technical terms (simple check)
        technical_terms = ["api", "ssl", "dns", "server", "database", "integration", "authentication"]
        tech_count = sum(1 for term in technical_terms if term.lower() in query.lower())
        if tech_count > 0:
            complexity_indicators += min(0.4, tech_count * 0.1)
        
        # Multiple issues mentioned
        issue_indicators = ["also", "additionally", "furthermore", "another problem", "second issue"]
        multi_issue = sum(1 for indicator in issue_indicators if indicator in query.lower())
        if multi_issue > 0:
            complexity_indicators += 0.3
        
        return min(1.0, complexity_indicators)
    
    def _analyze_repeat_issues(self, conversation_history: List[Dict[str, Any]]) -> float:
        """Analyze if customer has repeated issues."""
        if len(conversation_history) < 3:
            return 0.0
        
        # Check for similar issues in recent messages
        user_messages = [msg for msg in conversation_history if msg.get("role") == "user"]
        
        # Simple check: if conversation is long, customer might be having ongoing issues
        if len(user_messages) > 5:
            return 0.3
        elif len(user_messages) > 3:
            return 0.2
        
        return 0.0
    
    def _assess_customer_value(self, context: Dict[str, Any] = None) -> float:
        """Assess customer value for prioritization (mock implementation)."""
        # In production, this would check customer tier, purchase history, etc.
        if context and context.get("customer_tier") == "premium":
            return 0.3
        elif context and context.get("customer_tier") == "vip":
            return 0.5
        
        return 0.0
    
    def _determine_priority(self, escalation_score: float, factors: List[Dict[str, Any]]) -> str:
        """Determine escalation priority."""
        if escalation_score >= 0.8:
            return "urgent"
        elif escalation_score >= 0.6:
            return "high"
        elif escalation_score >= 0.4:
            return "medium"
        else:
            return "low"
    
    def _get_primary_escalation_reason(self, factors: List[Dict[str, Any]]) -> str:
        """Get the primary reason for escalation."""
        if not factors:
            return "No escalation needed"
        
        # Find the factor with highest score
        primary_factor = max(factors, key=lambda x: x["score"])
        
        reason_mapping = {
            "low_confidence": "System unable to provide confident response",
            "emotional_intensity": "Customer expressing high frustration or emotion",
            "escalation_keywords": "Customer explicitly requesting escalation",
            "query_complexity": "Query too complex for automated handling",
            "repeat_issues": "Customer has ongoing unresolved issues",
            "customer_value": "High-value customer requiring special attention"
        }
        
        return reason_mapping.get(primary_factor["factor"], "Multiple escalation factors detected")
    
    async def _create_escalation_request(
        self,
        conversation_id: str,
        query: str,
        analysis: Dict[str, Any],
        context: Dict[str, Any] = None
    ) -> EscalationRequest:
        """Create an escalation request."""
        return EscalationRequest(
            conversation_id=conversation_id,
            reason=analysis["reason"],
            priority=analysis["priority"],
            customer_info={
                "conversation_id": conversation_id,
                "query": query,
                "escalation_score": analysis["escalation_score"]
            },
            context={
                "factors": analysis["factors"],
                "timestamp": datetime.utcnow().isoformat(),
                "original_query": query
            }
        )
    
    async def _send_escalation(self, escalation_request: EscalationRequest) -> Dict[str, Any]:
        """Send escalation to human support (mock implementation)."""
        # In production, this would integrate with ticketing systems like ServiceNow,
        # send notifications via Teams/Slack, or trigger workflows
        
        self.logger.info(
            "Escalation created",
            conversation_id=escalation_request.conversation_id,
            priority=escalation_request.priority,
            reason=escalation_request.reason
        )
        
        return {
            "ticket_id": f"ESC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            "status": "created",
            "estimated_response_time": "15 minutes" if escalation_request.priority == "urgent" else "2 hours"
        }
    
    def _generate_escalation_response(self, analysis: Dict[str, Any]) -> str:
        """Generate response when escalation is triggered."""
        priority = analysis.get("priority", "medium")
        reason = analysis.get("reason", "")
        
        if priority == "urgent":
            return (
                "I understand this is an urgent matter, and I've immediately escalated "
                "your case to our specialized support team. A senior agent will contact "
                "you within 15 minutes to resolve this issue."
            )
        elif priority == "high":
            return (
                "I can see this requires specialized attention, so I've escalated your "
                "case to our expert team. You can expect to hear from a senior support "
                "agent within the next hour."
            )
        else:
            return (
                "I've forwarded your case to our specialized team who can better assist "
                "with this matter. They will review your case and get back to you within "
                "2 hours with a detailed response."
            )
    
    def _get_time(self) -> float:
        """Get current time for timing calculations."""
        import time
        return time.time()
