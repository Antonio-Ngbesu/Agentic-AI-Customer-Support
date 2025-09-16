"""
Security utilities and configurations for Customer Support System.
"""

import os
import hashlib
import secrets
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from functools import wraps
import re

try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    import base64
except ImportError:
    Fernet = PBKDF2HMAC = hashes = base64 = None

try:
    import jwt
    from passlib.context import CryptContext
except ImportError:
    jwt = CryptContext = None


class SecurityConfig:
    """Security configuration and constants."""
    
    # Security headers
    SECURITY_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()"
    }
    
    # Rate limiting
    RATE_LIMIT_REQUESTS = 100
    RATE_LIMIT_WINDOW = 60  # seconds
    
    # Password requirements
    MIN_PASSWORD_LENGTH = 12
    REQUIRE_UPPERCASE = True
    REQUIRE_LOWERCASE = True
    REQUIRE_DIGITS = True
    REQUIRE_SPECIAL_CHARS = True
    
    # Session security
    SESSION_TIMEOUT = 3600  # 1 hour
    MAX_SESSION_DURATION = 86400  # 24 hours
    
    # API key security
    API_KEY_LENGTH = 32
    API_KEY_EXPIRY_DAYS = 90


class DataEncryption:
    """Data encryption and decryption utilities."""
    
    def __init__(self, encryption_key: Optional[str] = None):
        """Initialize encryption with key."""
        self.logger = logging.getLogger(__name__)
        
        if not Fernet:
            self.logger.warning("Cryptography library not available - encryption disabled")
            self._cipher = None
            return
        
        if encryption_key:
            self._key = encryption_key.encode()
        else:
            self._key = os.environ.get('ENCRYPTION_KEY', '').encode()
        
        if not self._key:
            self.logger.warning("No encryption key provided - generating temporary key")
            self._key = Fernet.generate_key()
        
        try:
            self._cipher = Fernet(self._key)
        except Exception as e:
            self.logger.error(f"Failed to initialize encryption: {e}")
            self._cipher = None
    
    def encrypt(self, data: str) -> str:
        """Encrypt string data."""
        if not self._cipher:
            return data  # Return unencrypted if cipher not available
        
        try:
            encrypted_data = self._cipher.encrypt(data.encode())
            return base64.urlsafe_b64encode(encrypted_data).decode()
        except Exception as e:
            self.logger.error(f"Encryption failed: {e}")
            return data
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt string data."""
        if not self._cipher:
            return encrypted_data  # Return as-is if cipher not available
        
        try:
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = self._cipher.decrypt(decoded_data)
            return decrypted_data.decode()
        except Exception as e:
            self.logger.error(f"Decryption failed: {e}")
            return encrypted_data
    
    def encrypt_dict(self, data: Dict[str, Any], fields_to_encrypt: List[str]) -> Dict[str, Any]:
        """Encrypt specific fields in a dictionary."""
        encrypted_data = data.copy()
        
        for field in fields_to_encrypt:
            if field in encrypted_data and encrypted_data[field]:
                encrypted_data[field] = self.encrypt(str(encrypted_data[field]))
        
        return encrypted_data
    
    def decrypt_dict(self, data: Dict[str, Any], fields_to_decrypt: List[str]) -> Dict[str, Any]:
        """Decrypt specific fields in a dictionary."""
        decrypted_data = data.copy()
        
        for field in fields_to_decrypt:
            if field in decrypted_data and decrypted_data[field]:
                decrypted_data[field] = self.decrypt(decrypted_data[field])
        
        return decrypted_data


class InputValidator:
    """Input validation and sanitization."""
    
    def __init__(self):
        """Initialize validator."""
        self.logger = logging.getLogger(__name__)
        
        # Common patterns
        self.email_pattern = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
        self.phone_pattern = re.compile(r'^\+?1?[- ]?\(?[0-9]{3}\)?[- ]?[0-9]{3}[- ]?[0-9]{4}$')
        self.alphanumeric_pattern = re.compile(r'^[a-zA-Z0-9_-]+$')
        
        # Dangerous patterns to block
        self.sql_injection_patterns = [
            r'(\bunion\b.*\bselect\b)',
            r'(\bselect\b.*\bfrom\b)',
            r'(\binsert\b.*\binto\b)',
            r'(\bupdate\b.*\bset\b)',
            r'(\bdelete\b.*\bfrom\b)',
            r'(\bdrop\b.*\btable\b)',
            r'(--|#|\*\/)',
        ]
        
        self.xss_patterns = [
            r'<script[^>]*>.*?</script>',
            r'javascript:',
            r'on\w+\s*=',
            r'<iframe[^>]*>.*?</iframe>',
        ]
    
    def validate_email(self, email: str) -> bool:
        """Validate email format."""
        if not email or len(email) > 254:
            return False
        return bool(self.email_pattern.match(email))
    
    def validate_phone(self, phone: str) -> bool:
        """Validate phone number format."""
        if not phone:
            return False
        return bool(self.phone_pattern.match(phone))
    
    def sanitize_string(self, text: str, max_length: int = 1000) -> str:
        """Sanitize and truncate string input."""
        if not text:
            return ""
        
        # Remove null bytes and control characters
        sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Truncate to max length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        return sanitized.strip()
    
    def check_sql_injection(self, text: str) -> bool:
        """Check for potential SQL injection patterns."""
        text_lower = text.lower()
        
        for pattern in self.sql_injection_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                self.logger.warning(f"Potential SQL injection detected: {pattern}")
                return True
        
        return False
    
    def check_xss(self, text: str) -> bool:
        """Check for potential XSS patterns."""
        for pattern in self.xss_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                self.logger.warning(f"Potential XSS detected: {pattern}")
                return True
        
        return False
    
    def validate_input(self, text: str, max_length: int = 1000) -> Dict[str, Any]:
        """Comprehensive input validation."""
        if not text:
            return {"valid": True, "sanitized": "", "issues": []}
        
        issues = []
        
        # Check for malicious patterns
        if self.check_sql_injection(text):
            issues.append("potential_sql_injection")
        
        if self.check_xss(text):
            issues.append("potential_xss")
        
        # Sanitize the text
        sanitized = self.sanitize_string(text, max_length)
        
        # Check if sanitization changed the input significantly
        if len(sanitized) < len(text) * 0.8:
            issues.append("significant_sanitization")
        
        return {
            "valid": len(issues) == 0,
            "sanitized": sanitized,
            "issues": issues,
            "original_length": len(text),
            "sanitized_length": len(sanitized)
        }


class APIKeyManager:
    """API key generation and validation."""
    
    def __init__(self):
        """Initialize API key manager."""
        self.logger = logging.getLogger(__name__)
        self.active_keys = {}  # In production, use a database
    
    def generate_api_key(self, user_id: str, permissions: List[str] = None) -> Dict[str, Any]:
        """Generate a new API key."""
        key = secrets.token_urlsafe(SecurityConfig.API_KEY_LENGTH)
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        
        expiry_date = datetime.utcnow() + timedelta(days=SecurityConfig.API_KEY_EXPIRY_DAYS)
        
        key_info = {
            "key_hash": key_hash,
            "user_id": user_id,
            "permissions": permissions or [],
            "created_at": datetime.utcnow().isoformat(),
            "expires_at": expiry_date.isoformat(),
            "is_active": True,
            "usage_count": 0
        }
        
        self.active_keys[key_hash] = key_info
        
        self.logger.info(f"API key generated for user {user_id}")
        
        return {
            "api_key": key,
            "expires_at": expiry_date.isoformat(),
            "permissions": permissions or []
        }
    
    def validate_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """Validate API key and return key info."""
        if not api_key:
            return None
        
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        key_info = self.active_keys.get(key_hash)
        
        if not key_info:
            self.logger.warning("Invalid API key used")
            return None
        
        if not key_info["is_active"]:
            self.logger.warning("Inactive API key used")
            return None
        
        # Check expiry
        expiry_date = datetime.fromisoformat(key_info["expires_at"])
        if datetime.utcnow() > expiry_date:
            self.logger.warning("Expired API key used")
            key_info["is_active"] = False
            return None
        
        # Update usage count
        key_info["usage_count"] += 1
        key_info["last_used"] = datetime.utcnow().isoformat()
        
        return key_info
    
    def revoke_api_key(self, api_key: str) -> bool:
        """Revoke an API key."""
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        key_info = self.active_keys.get(key_hash)
        
        if key_info:
            key_info["is_active"] = False
            key_info["revoked_at"] = datetime.utcnow().isoformat()
            self.logger.info(f"API key revoked for user {key_info['user_id']}")
            return True
        
        return False


class RateLimiter:
    """Simple rate limiter for API endpoints."""
    
    def __init__(self):
        """Initialize rate limiter."""
        self.requests = {}  # In production, use Redis
        self.logger = logging.getLogger(__name__)
    
    def is_allowed(self, identifier: str, max_requests: int = None, window: int = None) -> bool:
        """Check if request is allowed based on rate limits."""
        max_requests = max_requests or SecurityConfig.RATE_LIMIT_REQUESTS
        window = window or SecurityConfig.RATE_LIMIT_WINDOW
        
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window)
        
        # Clean old requests
        if identifier in self.requests:
            self.requests[identifier] = [
                req_time for req_time in self.requests[identifier]
                if req_time > window_start
            ]
        else:
            self.requests[identifier] = []
        
        # Check if under limit
        if len(self.requests[identifier]) >= max_requests:
            self.logger.warning(f"Rate limit exceeded for {identifier}")
            return False
        
        # Add current request
        self.requests[identifier].append(now)
        return True
    
    def get_remaining_requests(self, identifier: str, max_requests: int = None) -> int:
        """Get remaining requests for identifier."""
        max_requests = max_requests or SecurityConfig.RATE_LIMIT_REQUESTS
        current_requests = len(self.requests.get(identifier, []))
        return max(0, max_requests - current_requests)


class SecurityMiddleware:
    """Security middleware for FastAPI."""
    
    def __init__(self):
        """Initialize security middleware."""
        self.rate_limiter = RateLimiter()
        self.input_validator = InputValidator()
        self.logger = logging.getLogger(__name__)
    
    async def security_middleware(self, request, call_next):
        """Apply security measures to requests."""
        # Get client IP
        client_ip = request.client.host
        
        # Rate limiting
        if not self.rate_limiter.is_allowed(client_ip):
            from fastapi import HTTPException
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Add security headers to response
        response = await call_next(request)
        
        for header, value in SecurityConfig.SECURITY_HEADERS.items():
            response.headers[header] = value
        
        return response


def require_api_key(api_key_manager: APIKeyManager):
    """Decorator to require valid API key."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract API key from request
            # This would typically come from headers or query params
            api_key = kwargs.get('api_key') or getattr(args[0], 'api_key', None)
            
            if not api_key:
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="API key required")
            
            key_info = api_key_manager.validate_api_key(api_key)
            if not key_info:
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="Invalid API key")
            
            # Add key info to request context
            kwargs['api_key_info'] = key_info
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def sanitize_output(data: Any, sensitive_fields: List[str] = None) -> Any:
    """Sanitize output data to remove sensitive information."""
    sensitive_fields = sensitive_fields or [
        'password', 'api_key', 'secret', 'token', 'private_key',
        'ssn', 'credit_card', 'bank_account'
    ]
    
    if isinstance(data, dict):
        sanitized = {}
        for key, value in data.items():
            if any(field in key.lower() for field in sensitive_fields):
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = sanitize_output(value, sensitive_fields)
        return sanitized
    
    elif isinstance(data, list):
        return [sanitize_output(item, sensitive_fields) for item in data]
    
    return data


# Global instances
data_encryption = DataEncryption()
input_validator = InputValidator()
api_key_manager = APIKeyManager()
security_middleware = SecurityMiddleware()


def get_security_headers() -> Dict[str, str]:
    """Get security headers for responses."""
    return SecurityConfig.SECURITY_HEADERS.copy()


def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    if not CryptContext:
        # Fallback to simple hash (not recommended for production)
        return hashlib.sha256(password.encode()).hexdigest()
    
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash."""
    if not CryptContext:
        # Fallback verification
        return hashlib.sha256(plain_password.encode()).hexdigest() == hashed_password
    
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.verify(plain_password, hashed_password)
