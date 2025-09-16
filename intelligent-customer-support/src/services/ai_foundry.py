"""
Azure AI Foundry integration service.
"""

import json
from typing import Dict, Any, List, Optional
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ConnectionType
from openai import AzureOpenAI

from src.utils.config import settings
from src.utils.logging import get_logger, log_azure_operation

logger = get_logger(__name__)


class AIFoundryService:
    """Service for Azure AI Foundry operations."""
    
    def __init__(self):
        self.credential = None
        self.project_client = None
        self.openai_client = None
        self._setup_clients()
    
    def _setup_clients(self) -> None:
        """Initialize AI Foundry and OpenAI clients."""
        try:
            # Setup credential
            self.credential = DefaultAzureCredential()
            
            # Setup AI Foundry project client
            if settings.azure_ai_project_name:
                self.project_client = AIProjectClient(
                    endpoint=settings.azure_ai_endpoint,
                    credential=self.credential,
                    project_name=settings.azure_ai_project_name
                )
            
            # Setup OpenAI client
            self.openai_client = AzureOpenAI(
                api_key=settings.azure_ai_key,
                api_version="2024-02-15-preview",
                azure_endpoint=settings.azure_ai_endpoint
            )
            
            logger.info("AI Foundry service initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize AI Foundry service: {e}")
            raise
    
    async def get_model_deployments(self) -> List[Dict[str, Any]]:
        """Get available model deployments."""
        try:
            if not self.project_client:
                return []
            
            deployments = self.project_client.deployments.list()
            deployment_list = []
            
            for deployment in deployments:
                deployment_list.append({
                    "name": deployment.name,
                    "model_name": deployment.model.name if deployment.model else None,
                    "status": deployment.provisioning_state,
                    "endpoint": deployment.endpoint_uri if hasattr(deployment, 'endpoint_uri') else None
                })
            
            log_azure_operation(
                "foundry_list_deployments",
                deployment_count=len(deployment_list),
                status="success"
            )
            
            return deployment_list
            
        except Exception as e:
            logger.error(f"Failed to get model deployments: {e}")
            return []
    
    async def create_chat_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
        **kwargs
    ) -> Dict[str, Any]:
        """Create chat completion using Azure OpenAI."""
        try:
            response = self.openai_client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            result = {
                "id": response.id,
                "content": response.choices[0].message.content,
                "role": response.choices[0].message.role,
                "finish_reason": response.choices[0].finish_reason,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                } if response.usage else None,
                "model": response.model,
                "created": response.created
            }
            
            log_azure_operation(
                "foundry_chat_completion",
                model=model,
                tokens_used=result["usage"]["total_tokens"] if result["usage"] else 0,
                status="success"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Chat completion failed: {e}")
            raise
    
    async def create_embedding(
        self,
        text: str,
        model: str = None
    ) -> List[float]:
        """Create text embedding."""
        try:
            embedding_model = model or settings.embedding_model
            
            response = self.openai_client.embeddings.create(
                model=embedding_model,
                input=text
            )
            
            embedding = response.data[0].embedding
            
            log_azure_operation(
                "foundry_create_embedding",
                model=embedding_model,
                input_length=len(text),
                embedding_dimension=len(embedding),
                status="success"
            )
            
            return embedding
            
        except Exception as e:
            logger.error(f"Embedding creation failed: {e}")
            raise
    
    async def evaluate_response(
        self,
        query: str,
        response: str,
        ground_truth: str = None
    ) -> Dict[str, Any]:
        """Evaluate response quality using AI Foundry evaluation."""
        try:
            # This would use AI Foundry's evaluation capabilities
            # For now, implement a basic evaluation
            
            evaluation_prompt = f"""
            Evaluate this customer service response on a scale of 1-5 for:
            - Relevance: How well does it address the query?
            - Helpfulness: How useful is the information provided?
            - Tone: How appropriate is the tone for customer service?
            
            Query: {query}
            Response: {response}
            
            Return JSON format:
            {{
                "relevance_score": 1-5,
                "helpfulness_score": 1-5,
                "tone_score": 1-5,
                "overall_score": 1-5,
                "feedback": "brief explanation"
            }}
            """
            
            eval_response = await self.create_chat_completion(
                model=settings.reasoning_model,
                messages=[{"role": "user", "content": evaluation_prompt}],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            evaluation = json.loads(eval_response["content"])
            
            log_azure_operation(
                "foundry_evaluate_response",
                overall_score=evaluation.get("overall_score", 0),
                status="success"
            )
            
            return evaluation
            
        except Exception as e:
            logger.error(f"Response evaluation failed: {e}")
            return {
                "relevance_score": 3,
                "helpfulness_score": 3,
                "tone_score": 3,
                "overall_score": 3,
                "feedback": f"Evaluation failed: {str(e)}"
            }
    
    async def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """Get information about a specific model."""
        try:
            # This would query AI Foundry for model information
            # For now, return basic info for common models
            
            model_info = {
                "gpt-4o": {
                    "type": "chat",
                    "max_tokens": 128000,
                    "context_window": 128000,
                    "capabilities": ["chat", "reasoning", "function_calling"]
                },
                "phi-3-mini": {
                    "type": "chat",
                    "max_tokens": 4096,
                    "context_window": 4096,
                    "capabilities": ["chat", "classification"]
                },
                "text-embedding-3-small": {
                    "type": "embedding",
                    "dimensions": 1536,
                    "max_input": 8191,
                    "capabilities": ["embedding"]
                }
            }
            
            return model_info.get(model_name, {
                "type": "unknown",
                "max_tokens": 4096,
                "context_window": 4096,
                "capabilities": []
            })
            
        except Exception as e:
            logger.error(f"Failed to get model info: {e}")
            return {}
    
    async def track_usage(self, operation: str, metadata: Dict[str, Any] = None) -> None:
        """Track usage for cost monitoring."""
        try:
            usage_data = {
                "operation": operation,
                "timestamp": log_azure_operation("track_usage", operation=operation, **(metadata or {})),
                "metadata": metadata or {}
            }
            
            # In production, this would send to Azure Monitor or Application Insights
            logger.info("Usage tracked", **usage_data)
            
        except Exception as e:
            logger.warning(f"Failed to track usage: {e}")


# Global service instance
ai_foundry_service = AIFoundryService()
