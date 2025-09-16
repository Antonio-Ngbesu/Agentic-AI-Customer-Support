"""
Logging configuration for the Customer Support Agent System.
"""

import sys
import json
import logging
import structlog
from typing import Any, Dict
from azure.monitor.opentelemetry import configure_azure_monitor
from src.utils.config import settings


def setup_logging() -> None:
    """Configure structured logging with Azure Application Insights integration."""
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() if settings.log_format == "json" else structlog.dev.ConsoleRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.value),
    )
    
    # Configure Azure Application Insights if connection string is provided
    if settings.applicationinsights_connection_string:
        configure_azure_monitor(
            connection_string=settings.applicationinsights_connection_string
        )
    
    # Set logging levels for Azure SDKs to reduce noise
    logging.getLogger("azure").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


class StructuredLogFormatter(logging.Formatter):
    """Custom formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_entry = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        if hasattr(record, "extra") and record.extra:
            log_entry.update(record.extra)
        
        return json.dumps(log_entry)


def log_azure_operation(operation_name: str, **kwargs: Any) -> Dict[str, Any]:
    """Log Azure operation with structured metadata."""
    logger = get_logger("azure_operations")
    
    log_data = {
        "operation": operation_name,
        "environment": settings.environment.value,
        **kwargs
    }
    
    logger.info("Azure operation executed", **log_data)
    return log_data


def log_agent_interaction(
    agent_name: str,
    query: str,
    response: str,
    duration_ms: float,
    **kwargs: Any
) -> None:
    """Log agent interaction for monitoring and analysis."""
    logger = get_logger("agent_interactions")
    
    logger.info(
        "Agent interaction completed",
        agent=agent_name,
        query_length=len(query),
        response_length=len(response),
        duration_ms=duration_ms,
        **kwargs
    )
