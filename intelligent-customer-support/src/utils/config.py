"""
Configuration settings for the Customer Support Agent System.
Handles environment variables and application settings.
"""

from typing import Optional, List
from pydantic import BaseSettings, Field
from enum import Enum


class Environment(str, Enum):
    """Application environment types."""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class LogLevel(str, Enum):
    """Logging levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Environment
    environment: Environment = Field(default=Environment.DEVELOPMENT)
    
    # Azure Authentication
    azure_client_id: Optional[str] = Field(default=None, env="AZURE_CLIENT_ID")
    azure_client_secret: Optional[str] = Field(default=None, env="AZURE_CLIENT_SECRET")
    azure_tenant_id: Optional[str] = Field(default=None, env="AZURE_TENANT_ID")
    azure_subscription_id: Optional[str] = Field(default=None, env="AZURE_SUBSCRIPTION_ID")
    azure_resource_group: Optional[str] = Field(default=None, env="AZURE_RESOURCE_GROUP")
    
    # Azure AI Foundry
    azure_ai_project_name: Optional[str] = Field(default=None, env="AZURE_AI_PROJECT_NAME")
    azure_ai_endpoint: Optional[str] = Field(default=None, env="AZURE_AI_ENDPOINT")
    azure_ai_key: Optional[str] = Field(default=None, env="AZURE_AI_KEY")
    
    # Azure Cosmos DB
    azure_cosmos_endpoint: Optional[str] = Field(default=None, env="AZURE_COSMOS_ENDPOINT")
    azure_cosmos_key: Optional[str] = Field(default=None, env="AZURE_COSMOS_KEY")
    azure_cosmos_database_name: str = Field(default="customer_support", env="AZURE_COSMOS_DATABASE_NAME")
    azure_cosmos_container_name: str = Field(default="conversations", env="AZURE_COSMOS_CONTAINER_NAME")
    
    # Azure AI Search
    azure_search_endpoint: Optional[str] = Field(default=None, env="AZURE_SEARCH_ENDPOINT")
    azure_search_key: Optional[str] = Field(default=None, env="AZURE_SEARCH_KEY")
    azure_search_index_name: str = Field(default="customer_data", env="AZURE_SEARCH_INDEX_NAME")
    
    # Azure Storage
    azure_storage_account_name: Optional[str] = Field(default=None, env="AZURE_STORAGE_ACCOUNT_NAME")
    azure_storage_account_key: Optional[str] = Field(default=None, env="AZURE_STORAGE_ACCOUNT_KEY")
    azure_storage_container_name: str = Field(default="customer-data", env="AZURE_STORAGE_CONTAINER_NAME")
    
    # Azure Key Vault
    azure_keyvault_url: Optional[str] = Field(default=None, env="AZURE_KEYVAULT_URL")
    
    # Application Configuration
    api_host: str = Field(default="0.0.0.0", env="API_HOST")
    api_port: int = Field(default=8000, env="API_PORT")
    ui_port: int = Field(default=8501, env="UI_PORT")
    
    # Model Configuration
    router_model: str = Field(default="phi-3-mini", env="ROUTER_MODEL")
    reasoning_model: str = Field(default="gpt-4o", env="REASONING_MODEL")
    embedding_model: str = Field(default="text-embedding-3-small", env="EMBEDDING_MODEL")
    
    # Application Insights
    applicationinsights_connection_string: Optional[str] = Field(
        default=None, 
        env="APPLICATIONINSIGHTS_CONNECTION_STRING"
    )
    
    # Logging
    log_level: LogLevel = Field(default=LogLevel.INFO, env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    
    # Agent Configuration
    max_conversation_turns: int = Field(default=10)
    response_timeout_seconds: int = Field(default=30)
    max_tokens: int = Field(default=1000)
    temperature: float = Field(default=0.7)
    
    # Rate Limiting
    rate_limit_requests_per_minute: int = Field(default=60)
    rate_limit_requests_per_hour: int = Field(default=1000)
    
    # Security
    allowed_origins: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8501", "http://127.0.0.1:8501"]
    )
    
    class Config:
        """Pydantic configuration."""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings."""
    return settings
