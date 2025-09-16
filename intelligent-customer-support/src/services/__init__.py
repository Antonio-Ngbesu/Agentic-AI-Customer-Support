"""
Service initialization module.
"""

from src.services.azure_services import (
    cosmos_service,
    blob_service, 
    search_service,
    keyvault_service
)
from src.services.ai_foundry import ai_foundry_service
from src.utils.logging import get_logger

logger = get_logger(__name__)


async def initialize_services():
    """Initialize all Azure services."""
    try:
        logger.info("Initializing Azure services...")
        
        # Test connections (optional, can be removed in production)
        services_status = {}
        
        # Test AI Foundry
        try:
            deployments = await ai_foundry_service.get_model_deployments()
            services_status["ai_foundry"] = "connected"
            logger.info(f"AI Foundry: {len(deployments)} deployments available")
        except Exception as e:
            services_status["ai_foundry"] = f"error: {str(e)}"
            logger.warning(f"AI Foundry connection failed: {e}")
        
        # Test other services would go here...
        # For now, assume they're configured correctly
        services_status.update({
            "cosmos_db": "configured",
            "blob_storage": "configured", 
            "ai_search": "configured",
            "key_vault": "configured"
        })
        
        logger.info("Service initialization completed", services=services_status)
        return services_status
        
    except Exception as e:
        logger.error(f"Service initialization failed: {e}")
        raise


# Export services
__all__ = [
    "cosmos_service",
    "blob_service", 
    "search_service",
    "keyvault_service",
    "ai_foundry_service",
    "initialize_services"
]
