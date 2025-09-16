"""
Retrieval Agent - Fetches relevant information using RAG with Azure AI Search.
"""

import json
from typing import Dict, Any, List, Optional
from azure.search.documents.models import VectorizedQuery

from src.agents.base import BaseAgent
from src.models import AgentType, AgentResponse, QueryType
from src.services.azure_services import search_service
from src.utils.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


class RetrievalAgent(BaseAgent):
    """Agent responsible for retrieving relevant information using RAG."""
    
    def __init__(self):
        super().__init__(AgentType.RETRIEVAL, "retrieval")
        self.embedding_client = None
        self._setup_embedding_client()
    
    def _setup_embedding_client(self) -> None:
        """Initialize the embedding client for vector search."""
        try:
            from openai import AzureOpenAI
            self.embedding_client = AzureOpenAI(
                api_key=settings.azure_ai_key,
                api_version="2024-02-15-preview",
                azure_endpoint=settings.azure_ai_endpoint
            )
            self.logger.info("Retrieval agent embedding client initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize embedding client: {e}")
            raise
    
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any] = None) -> AgentResponse:
        """Retrieve relevant information for the query."""
        start_time = self._get_time()
        
        try:
            self._validate_input(input_data, ["query"])
            
            query = input_data["query"]
            query_type = input_data.get("query_type", QueryType.GENERAL.value)
            conversation_id = input_data.get("conversation_id")
            
            # Enhance query with context
            enhanced_query = await self._enhance_query_with_context(query, query_type, context)
            
            # Perform hybrid search (keyword + semantic)
            search_results = await self._perform_hybrid_search(enhanced_query, query_type)
            
            # Rank and filter results
            ranked_results = await self._rank_and_filter_results(search_results, query, query_type)
            
            # Generate response
            confidence = self._calculate_retrieval_confidence(ranked_results, query)
            reasoning = f"Retrieved {len(ranked_results)} relevant documents for {query_type} query"
            
            processing_time = (self._get_time() - start_time) * 1000
            
            return self._create_response(
                content=f"Retrieved {len(ranked_results)} relevant documents",
                confidence=confidence,
                reasoning=reasoning,
                metadata={
                    "documents": ranked_results,
                    "total_results": len(search_results),
                    "search_query": enhanced_query,
                    "query_type": query_type,
                    "retrieval_method": "hybrid_search"
                },
                processing_time_ms=processing_time
            )
            
        except Exception as e:
            processing_time = (self._get_time() - start_time) * 1000
            self.logger.error("Retrieval agent processing failed", error=str(e))
            
            return self._create_response(
                content="No relevant information found",
                confidence=0.0,
                reasoning=f"Retrieval failed: {str(e)}",
                metadata={
                    "documents": [],
                    "total_results": 0,
                    "search_query": input_data["query"],
                    "query_type": query_type,
                    "error": True
                },
                processing_time_ms=processing_time
            )
    
    async def _enhance_query_with_context(
        self, 
        query: str, 
        query_type: str, 
        context: Dict[str, Any] = None
    ) -> str:
        """Enhance the search query with context and query type information."""
        enhanced_query = query
        
        # Add query type context
        type_context = {
            QueryType.ORDER_STATUS.value: "order status shipping delivery tracking",
            QueryType.PRODUCT_INQUIRY.value: "product specifications features price availability",
            QueryType.TECHNICAL_SUPPORT.value: "troubleshooting help guide instructions",
            QueryType.BILLING.value: "billing payment invoice charges",
            QueryType.RETURN_REFUND.value: "return refund exchange policy",
            QueryType.GENERAL.value: "general information help"
        }
        
        if query_type in type_context:
            enhanced_query += f" {type_context[query_type]}"
        
        # Add conversation context if available
        if context and context.get("conversation_history"):
            recent_messages = context["conversation_history"][-2:]  # Last 2 messages
            for msg in recent_messages:
                if msg.get("role") == "user" and len(msg.get("content", "")) > 10:
                    # Add key terms from recent user messages
                    enhanced_query += f" {self._extract_key_terms(msg['content'])}"
        
        return enhanced_query.strip()
    
    async def _perform_hybrid_search(self, query: str, query_type: str) -> List[Dict[str, Any]]:
        """Perform hybrid search combining keyword and semantic search."""
        try:
            # Generate query embedding for semantic search
            query_embedding = await self._get_query_embedding(query)
            
            # Construct search filters based on query type
            filter_expression = self._build_search_filter(query_type)
            
            # Perform search with both keyword and vector components
            search_results = await search_service.search_documents(
                query=query,
                top=10,  # Get more results for ranking
                filter_expression=filter_expression
            )
            
            # If embedding is available, also perform vector search
            if query_embedding:
                vector_results = await self._perform_vector_search(query_embedding, filter_expression)
                # Combine and deduplicate results
                search_results = self._merge_search_results(search_results, vector_results)
            
            return search_results
            
        except Exception as e:
            self.logger.error("Hybrid search failed", error=str(e))
            # Fallback to simple keyword search
            return await self._fallback_keyword_search(query, query_type)
    
    async def _get_query_embedding(self, query: str) -> Optional[List[float]]:
        """Generate embedding for the query."""
        try:
            response = self.embedding_client.embeddings.create(
                model=settings.embedding_model,
                input=query
            )
            return response.data[0].embedding
        except Exception as e:
            self.logger.warning(f"Failed to generate query embedding: {e}")
            return None
    
    async def _perform_vector_search(
        self, 
        query_embedding: List[float], 
        filter_expression: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search."""
        try:
            # This would use Azure AI Search vector search capabilities
            # For now, return empty list as placeholder
            return []
        except Exception as e:
            self.logger.warning(f"Vector search failed: {e}")
            return []
    
    def _build_search_filter(self, query_type: str) -> Optional[str]:
        """Build search filter based on query type."""
        # Map query types to content categories in the search index
        filter_mapping = {
            QueryType.ORDER_STATUS.value: "category eq 'orders' or category eq 'shipping'",
            QueryType.PRODUCT_INQUIRY.value: "category eq 'products' or category eq 'catalog'",
            QueryType.TECHNICAL_SUPPORT.value: "category eq 'support' or category eq 'troubleshooting'",
            QueryType.BILLING.value: "category eq 'billing' or category eq 'payments'",
            QueryType.RETURN_REFUND.value: "category eq 'returns' or category eq 'refunds'",
        }
        
        return filter_mapping.get(query_type)
    
    def _merge_search_results(
        self, 
        keyword_results: List[Dict[str, Any]], 
        vector_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Merge and deduplicate search results from different methods."""
        # Simple merge for now - in production, you'd implement sophisticated ranking
        all_results = keyword_results + vector_results
        
        # Remove duplicates based on document ID
        seen_ids = set()
        unique_results = []
        
        for result in all_results:
            doc_id = result.get("content", {}).get("id")
            if doc_id and doc_id not in seen_ids:
                seen_ids.add(doc_id)
                unique_results.append(result)
            elif not doc_id:  # No ID field, include anyway
                unique_results.append(result)
        
        return unique_results
    
    async def _fallback_keyword_search(self, query: str, query_type: str) -> List[Dict[str, Any]]:
        """Fallback keyword search when hybrid search fails."""
        try:
            filter_expression = self._build_search_filter(query_type)
            return await search_service.search_documents(
                query=query,
                top=5,
                filter_expression=filter_expression
            )
        except Exception as e:
            self.logger.error("Fallback search failed", error=str(e))
            return []
    
    async def _rank_and_filter_results(
        self, 
        results: List[Dict[str, Any]], 
        original_query: str, 
        query_type: str
    ) -> List[Dict[str, Any]]:
        """Rank and filter search results based on relevance."""
        if not results:
            return []
        
        # Filter by minimum score threshold
        min_score = 0.3
        filtered_results = [r for r in results if r.get("score", 0) >= min_score]
        
        # Sort by score (descending)
        ranked_results = sorted(filtered_results, key=lambda x: x.get("score", 0), reverse=True)
        
        # Take top N results
        max_results = 5
        top_results = ranked_results[:max_results]
        
        # Enhance results with additional metadata
        enhanced_results = []
        for result in top_results:
            enhanced_result = {
                "content": result.get("content", {}),
                "score": result.get("score", 0),
                "relevance": self._calculate_relevance_score(result, original_query),
                "source": result.get("content", {}).get("source", "unknown"),
                "category": result.get("content", {}).get("category", "general")
            }
            enhanced_results.append(enhanced_result)
        
        return enhanced_results
    
    def _calculate_relevance_score(self, result: Dict[str, Any], query: str) -> float:
        """Calculate a relevance score for the result."""
        # Simple relevance calculation based on search score
        base_score = result.get("score", 0)
        
        # Boost score for exact matches in title or key fields
        content = result.get("content", {})
        title = content.get("title", "").lower()
        description = content.get("description", "").lower()
        query_lower = query.lower()
        
        # Boost for title matches
        if any(word in title for word in query_lower.split()):
            base_score += 0.1
        
        # Boost for description matches
        if any(word in description for word in query_lower.split()):
            base_score += 0.05
        
        return min(1.0, base_score)  # Cap at 1.0
    
    def _calculate_retrieval_confidence(
        self, 
        results: List[Dict[str, Any]], 
        query: str
    ) -> float:
        """Calculate confidence in the retrieval results."""
        if not results:
            return 0.0
        
        # Base confidence on number and quality of results
        num_results = len(results)
        avg_score = sum(r.get("score", 0) for r in results) / num_results
        
        # Confidence factors
        quantity_factor = min(1.0, num_results / 3)  # Good if we have 3+ results
        quality_factor = avg_score
        
        # Combined confidence
        confidence = (quantity_factor * 0.4) + (quality_factor * 0.6)
        
        return min(1.0, confidence)
    
    def _extract_key_terms(self, text: str) -> str:
        """Extract key terms from text for query enhancement."""
        # Simple keyword extraction - in production, use NLP libraries
        import re
        
        # Remove common stop words and extract meaningful terms
        stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
        words = re.findall(r'\b\w+\b', text.lower())
        key_terms = [word for word in words if len(word) > 3 and word not in stop_words]
        
        # Return up to 3 key terms
        return " ".join(key_terms[:3])
    
    def _get_time(self) -> float:
        """Get current time for timing calculations."""
        import time
        return time.time()
