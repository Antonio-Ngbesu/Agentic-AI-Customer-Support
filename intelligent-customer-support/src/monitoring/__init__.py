"""
Monitoring and observability configuration for Customer Support System.
"""

import logging
import time
import json
from typing import Dict, Any, Optional
from functools import wraps
from dataclasses import dataclass
from datetime import datetime, timedelta
import asyncio

try:
    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry import trace, metrics
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.requests import RequestsInstrumentor
    from opentelemetry.instrumentation.logging import LoggingInstrumentor
    from opentelemetry.exporter.prometheus import PrometheusMetricReader
    from prometheus_client import Counter, Histogram, Gauge, generate_latest
except ImportError:
    # Fallback for when OpenTelemetry packages are not available
    configure_azure_monitor = None
    trace = metrics = None
    FastAPIInstrumentor = RequestsInstrumentor = LoggingInstrumentor = None
    PrometheusMetricReader = None
    Counter = Histogram = Gauge = generate_latest = None


@dataclass
class MetricData:
    """Structure for metric data."""
    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str]
    unit: Optional[str] = None


class ApplicationMetrics:
    """Application-specific metrics collector."""
    
    def __init__(self):
        """Initialize metrics collectors."""
        self.request_count = None
        self.request_duration = None
        self.agent_response_time = None
        self.confidence_score = None
        self.escalation_rate = None
        self.active_conversations = None
        self.error_rate = None
        
        if Counter and Histogram and Gauge:
            self._init_prometheus_metrics()
    
    def _init_prometheus_metrics(self):
        """Initialize Prometheus metrics."""
        self.request_count = Counter(
            'api_requests_total',
            'Total API requests',
            ['method', 'endpoint', 'status_code']
        )
        
        self.request_duration = Histogram(
            'api_request_duration_seconds',
            'API request duration',
            ['method', 'endpoint']
        )
        
        self.agent_response_time = Histogram(
            'agent_response_time_seconds',
            'Agent processing time',
            ['agent_type']
        )
        
        self.confidence_score = Histogram(
            'agent_confidence_score',
            'Agent confidence scores',
            ['agent_type']
        )
        
        self.escalation_rate = Counter(
            'escalations_total',
            'Total escalations',
            ['reason']
        )
        
        self.active_conversations = Gauge(
            'active_conversations',
            'Number of active conversations'
        )
        
        self.error_rate = Counter(
            'errors_total',
            'Total errors',
            ['error_type', 'service']
        )
    
    def record_request(self, method: str, endpoint: str, status_code: int, duration: float):
        """Record API request metrics."""
        if self.request_count and self.request_duration:
            self.request_count.labels(
                method=method,
                endpoint=endpoint,
                status_code=str(status_code)
            ).inc()
            
            self.request_duration.labels(
                method=method,
                endpoint=endpoint
            ).observe(duration)
    
    def record_agent_performance(self, agent_type: str, response_time: float, confidence: float):
        """Record agent performance metrics."""
        if self.agent_response_time and self.confidence_score:
            self.agent_response_time.labels(agent_type=agent_type).observe(response_time)
            self.confidence_score.labels(agent_type=agent_type).observe(confidence)
    
    def record_escalation(self, reason: str):
        """Record escalation metrics."""
        if self.escalation_rate:
            self.escalation_rate.labels(reason=reason).inc()
    
    def update_active_conversations(self, count: int):
        """Update active conversations gauge."""
        if self.active_conversations:
            self.active_conversations.set(count)
    
    def record_error(self, error_type: str, service: str):
        """Record error metrics."""
        if self.error_rate:
            self.error_rate.labels(error_type=error_type, service=service).inc()
    
    def get_prometheus_metrics(self) -> str:
        """Get Prometheus formatted metrics."""
        if generate_latest:
            return generate_latest().decode('utf-8')
        return ""


class PerformanceMonitor:
    """Performance monitoring utilities."""
    
    def __init__(self, metrics: ApplicationMetrics):
        """Initialize performance monitor."""
        self.metrics = metrics
        self.logger = logging.getLogger(__name__)
    
    def time_function(self, operation_name: str):
        """Decorator to time function execution."""
        def decorator(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = await func(*args, **kwargs)
                    duration = time.time() - start_time
                    
                    self.logger.info(
                        f"Operation {operation_name} completed",
                        extra={
                            "operation": operation_name,
                            "duration_ms": duration * 1000,
                            "status": "success"
                        }
                    )
                    return result
                    
                except Exception as e:
                    duration = time.time() - start_time
                    self.metrics.record_error(type(e).__name__, operation_name)
                    
                    self.logger.error(
                        f"Operation {operation_name} failed",
                        extra={
                            "operation": operation_name,
                            "duration_ms": duration * 1000,
                            "status": "error",
                            "error": str(e)
                        }
                    )
                    raise
            
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    duration = time.time() - start_time
                    
                    self.logger.info(
                        f"Operation {operation_name} completed",
                        extra={
                            "operation": operation_name,
                            "duration_ms": duration * 1000,
                            "status": "success"
                        }
                    )
                    return result
                    
                except Exception as e:
                    duration = time.time() - start_time
                    self.metrics.record_error(type(e).__name__, operation_name)
                    
                    self.logger.error(
                        f"Operation {operation_name} failed",
                        extra={
                            "operation": operation_name,
                            "duration_ms": duration * 1000,
                            "status": "error",
                            "error": str(e)
                        }
                    )
                    raise
            
            return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
        return decorator


class HealthChecker:
    """System health monitoring."""
    
    def __init__(self):
        """Initialize health checker."""
        self.logger = logging.getLogger(__name__)
        self.health_checks = {}
    
    def register_health_check(self, name: str, check_func):
        """Register a health check function."""
        self.health_checks[name] = check_func
    
    async def check_system_health(self) -> Dict[str, Any]:
        """Perform comprehensive system health check."""
        health_status = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {}
        }
        
        overall_healthy = True
        
        for name, check_func in self.health_checks.items():
            try:
                if asyncio.iscoroutinefunction(check_func):
                    result = await check_func()
                else:
                    result = check_func()
                
                health_status["checks"][name] = {
                    "status": "healthy" if result else "unhealthy",
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                if not result:
                    overall_healthy = False
                    
            except Exception as e:
                health_status["checks"][name] = {
                    "status": "error",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                }
                overall_healthy = False
                
                self.logger.error(f"Health check {name} failed: {e}")
        
        health_status["status"] = "healthy" if overall_healthy else "unhealthy"
        return health_status
    
    async def check_azure_service_health(self, service_name: str, client) -> bool:
        """Generic Azure service health check."""
        try:
            # Implement service-specific health checks
            if hasattr(client, 'get_service_properties'):
                await client.get_service_properties()
            elif hasattr(client, 'get_account_information'):
                await client.get_account_information()
            elif hasattr(client, 'list_indexes'):
                list(client.list_indexes())[:1]  # Just check if it's accessible
            
            return True
        except Exception as e:
            self.logger.warning(f"Health check failed for {service_name}: {e}")
            return False


class AlertManager:
    """Alert and notification management."""
    
    def __init__(self, webhook_url: Optional[str] = None):
        """Initialize alert manager."""
        self.webhook_url = webhook_url
        self.logger = logging.getLogger(__name__)
        self.alert_thresholds = {
            "high_latency_ms": 5000,
            "error_rate_percent": 5.0,
            "low_confidence_threshold": 0.3,
            "escalation_rate_percent": 10.0
        }
    
    def set_threshold(self, metric_name: str, threshold: float):
        """Set alert threshold for a metric."""
        self.alert_thresholds[metric_name] = threshold
    
    async def check_alerts(self, metrics_data: Dict[str, Any]):
        """Check metrics against thresholds and trigger alerts."""
        alerts = []
        
        # Check response time
        if metrics_data.get("avg_response_time_ms", 0) > self.alert_thresholds["high_latency_ms"]:
            alerts.append({
                "type": "high_latency",
                "message": f"High response time: {metrics_data['avg_response_time_ms']}ms",
                "severity": "warning",
                "threshold": self.alert_thresholds["high_latency_ms"]
            })
        
        # Check error rate
        error_rate = metrics_data.get("error_rate_percent", 0)
        if error_rate > self.alert_thresholds["error_rate_percent"]:
            alerts.append({
                "type": "high_error_rate",
                "message": f"High error rate: {error_rate}%",
                "severity": "critical",
                "threshold": self.alert_thresholds["error_rate_percent"]
            })
        
        # Check confidence scores
        avg_confidence = metrics_data.get("avg_confidence", 1.0)
        if avg_confidence < self.alert_thresholds["low_confidence_threshold"]:
            alerts.append({
                "type": "low_confidence",
                "message": f"Low average confidence: {avg_confidence}",
                "severity": "warning",
                "threshold": self.alert_thresholds["low_confidence_threshold"]
            })
        
        # Process alerts
        for alert in alerts:
            await self._send_alert(alert)
    
    async def _send_alert(self, alert: Dict[str, Any]):
        """Send alert notification."""
        self.logger.warning(
            f"ALERT: {alert['type']} - {alert['message']}",
            extra=alert
        )
        
        # Send to webhook if configured
        if self.webhook_url:
            try:
                import aiohttp
                async with aiohttp.ClientSession() as session:
                    await session.post(
                        self.webhook_url,
                        json={
                            "text": f"🚨 **{alert['type'].upper()}**\n{alert['message']}",
                            "alert": alert
                        }
                    )
            except Exception as e:
                self.logger.error(f"Failed to send alert webhook: {e}")


class TelemetryCollector:
    """Custom telemetry collection."""
    
    def __init__(self):
        """Initialize telemetry collector."""
        self.logger = logging.getLogger(__name__)
        self.custom_events = []
        self.custom_metrics = []
    
    def track_event(self, name: str, properties: Dict[str, Any] = None):
        """Track custom event."""
        event = {
            "name": name,
            "timestamp": datetime.utcnow().isoformat(),
            "properties": properties or {}
        }
        
        self.custom_events.append(event)
        
        self.logger.info(
            f"Custom event: {name}",
            extra={
                "event_name": name,
                "event_properties": properties
            }
        )
    
    def track_metric(self, name: str, value: float, tags: Dict[str, str] = None):
        """Track custom metric."""
        metric = MetricData(
            name=name,
            value=value,
            timestamp=datetime.utcnow(),
            tags=tags or {}
        )
        
        self.custom_metrics.append(metric)
        
        self.logger.info(
            f"Custom metric: {name} = {value}",
            extra={
                "metric_name": name,
                "metric_value": value,
                "metric_tags": tags
            }
        )
    
    def track_conversation_metrics(self, conversation_data: Dict[str, Any]):
        """Track conversation-specific metrics."""
        self.track_event("conversation_started", {
            "session_id": conversation_data.get("session_id"),
            "initial_query_length": len(conversation_data.get("content", "")),
            "has_context": bool(conversation_data.get("context"))
        })
        
        if conversation_data.get("escalated"):
            self.track_event("conversation_escalated", {
                "escalation_reason": conversation_data.get("escalation_reason"),
                "session_id": conversation_data.get("session_id")
            })
    
    def track_agent_metrics(self, agent_name: str, performance_data: Dict[str, Any]):
        """Track agent-specific metrics."""
        self.track_metric(
            f"agent_{agent_name}_response_time",
            performance_data.get("response_time", 0),
            {"agent": agent_name}
        )
        
        self.track_metric(
            f"agent_{agent_name}_confidence",
            performance_data.get("confidence", 0),
            {"agent": agent_name}
        )
        
        if performance_data.get("error"):
            self.track_event("agent_error", {
                "agent": agent_name,
                "error_type": performance_data.get("error_type"),
                "error_message": performance_data.get("error_message")
            })


# Global instances
application_metrics = ApplicationMetrics()
performance_monitor = PerformanceMonitor(application_metrics)
health_checker = HealthChecker()
alert_manager = AlertManager()
telemetry_collector = TelemetryCollector()


def configure_monitoring(
    connection_string: Optional[str] = None,
    service_name: str = "customer-support-api",
    enable_prometheus: bool = True
):
    """Configure application monitoring."""
    logger = logging.getLogger(__name__)
    
    try:
        # Configure Azure Monitor if available
        if configure_azure_monitor and connection_string:
            configure_azure_monitor(
                connection_string=connection_string,
                service_name=service_name
            )
            logger.info("Azure Monitor configured successfully")
        
        # Configure OpenTelemetry instrumentation
        if FastAPIInstrumentor:
            FastAPIInstrumentor.instrument()
            RequestsInstrumentor().instrument()
            LoggingInstrumentor().instrument()
            logger.info("OpenTelemetry instrumentation configured")
        
        # Configure Prometheus if enabled
        if enable_prometheus and PrometheusMetricReader:
            # PrometheusMetricReader will be configured by the metrics framework
            logger.info("Prometheus metrics enabled")
            
    except Exception as e:
        logger.warning(f"Failed to configure some monitoring features: {e}")


# Monitoring middleware for FastAPI
async def monitoring_middleware(request, call_next):
    """Middleware to monitor API requests."""
    start_time = time.time()
    
    try:
        response = await call_next(request)
        duration = time.time() - start_time
        
        application_metrics.record_request(
            method=request.method,
            endpoint=str(request.url.path),
            status_code=response.status_code,
            duration=duration
        )
        
        return response
        
    except Exception as e:
        duration = time.time() - start_time
        
        application_metrics.record_request(
            method=request.method,
            endpoint=str(request.url.path),
            status_code=500,
            duration=duration
        )
        
        application_metrics.record_error(
            error_type=type(e).__name__,
            service="api"
        )
        
        raise
