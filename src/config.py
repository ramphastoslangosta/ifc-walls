"""
Production configuration management for IFC Walls application.
"""

import os
import secrets
from pathlib import Path
from typing import Optional, List, Dict, Any
from environs import Env
from marshmallow import fields, validate, ValidationError
import structlog

logger = structlog.get_logger()


class Config:
    """Base configuration class with common settings."""
    
    def __init__(self):
        self.env = Env()
        self.env.read_env()  # Read .env file if present
        
    # Flask settings
    SECRET_KEY: str = None
    
    # Application settings
    APP_NAME: str = "IFC Walls Analyzer"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    TESTING: bool = False
    
    # File upload settings
    MAX_CONTENT_LENGTH: int = 100 * 1024 * 1024  # 100MB
    UPLOAD_FOLDER: Path = Path("uploads")
    RESULTS_FOLDER: Path = Path("results")
    ALLOWED_EXTENSIONS: set = {'.ifc'}
    
    # Security settings
    WTF_CSRF_ENABLED: bool = True
    WTF_CSRF_TIME_LIMIT: int = 3600  # 1 hour
    SESSION_COOKIE_SECURE: bool = True
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = 'Lax'
    
    # Rate limiting
    RATELIMIT_STORAGE_URL: str = "memory://"
    RATELIMIT_DEFAULT: str = "100 per hour"
    RATELIMIT_HEADERS_ENABLED: bool = True
    
    # File security
    VIRUS_SCANNING_ENABLED: bool = False
    QUARANTINE_FOLDER: Path = Path("quarantine")
    TEMP_FOLDER: Path = Path("temp")
    FILE_CLEANUP_INTERVAL: int = 3600  # 1 hour
    FILE_RETENTION_DAYS: int = 7
    TEMP_FILE_RETENTION_HOURS: int = 24
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    SENTRY_DSN: Optional[str] = None
    
    # Database
    DATABASE_URL: Optional[str] = None
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Monitoring
    PROMETHEUS_ENABLED: bool = False
    
    @classmethod
    def from_env(cls, env_name: str = None) -> 'Config':
        """Create configuration from environment variables."""
        if env_name is None:
            env_name = os.getenv('FLASK_ENV', 'development')
            
        if env_name == 'production':
            return ProductionConfig()
        elif env_name == 'testing':
            return TestingConfig()
        elif env_name == 'development':
            return DevelopmentConfig()
        else:
            logger.warning(f"Unknown environment '{env_name}', using development config")
            return DevelopmentConfig()
    
    def validate(self) -> List[str]:
        """Validate configuration and return list of errors."""
        errors = []
        
        # Validate required settings
        if not self.SECRET_KEY:
            errors.append("SECRET_KEY is required")
        elif len(self.SECRET_KEY) < 32:
            errors.append("SECRET_KEY must be at least 32 characters")
            
        # Validate paths
        try:
            self.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
            self.RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)
            self.TEMP_FOLDER.mkdir(parents=True, exist_ok=True)
            if self.VIRUS_SCANNING_ENABLED:
                self.QUARANTINE_FOLDER.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            errors.append(f"Cannot create required directories: {e}")
        
        # Validate file size limits
        if self.MAX_CONTENT_LENGTH <= 0:
            errors.append("MAX_CONTENT_LENGTH must be positive")
        elif self.MAX_CONTENT_LENGTH > 500 * 1024 * 1024:  # 500MB
            errors.append("MAX_CONTENT_LENGTH should not exceed 500MB")
            
        # Validate rate limiting
        if not self.RATELIMIT_STORAGE_URL:
            errors.append("RATELIMIT_STORAGE_URL is required")
            
        return errors
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary (excluding sensitive data)."""
        return {
            'APP_NAME': self.APP_NAME,
            'APP_VERSION': self.APP_VERSION,
            'DEBUG': self.DEBUG,
            'TESTING': self.TESTING,
            'MAX_CONTENT_LENGTH': self.MAX_CONTENT_LENGTH,
            'ALLOWED_EXTENSIONS': list(self.ALLOWED_EXTENSIONS),
            'VIRUS_SCANNING_ENABLED': self.VIRUS_SCANNING_ENABLED,
            'FILE_RETENTION_DAYS': self.FILE_RETENTION_DAYS,
            'TEMP_FILE_RETENTION_HOURS': self.TEMP_FILE_RETENTION_HOURS,
            'LOG_LEVEL': self.LOG_LEVEL,
            'PROMETHEUS_ENABLED': self.PROMETHEUS_ENABLED,
        }


class DevelopmentConfig(Config):
    """Development environment configuration."""
    
    def __init__(self):
        super().__init__()
        
        # Override development-specific settings
        self.DEBUG = self.env.bool('DEBUG', True)
        self.SECRET_KEY = self.env.str('SECRET_KEY', 'dev-secret-key-change-in-production')
        
        # Relaxed security for development
        self.SESSION_COOKIE_SECURE = False
        self.WTF_CSRF_ENABLED = self.env.bool('WTF_CSRF_ENABLED', False)
        
        # Development paths
        self.UPLOAD_FOLDER = Path(self.env.str('UPLOAD_FOLDER', 'dev_uploads'))
        self.RESULTS_FOLDER = Path(self.env.str('RESULTS_FOLDER', 'dev_results'))
        self.TEMP_FOLDER = Path(self.env.str('TEMP_FOLDER', 'dev_temp'))
        
        # Relaxed rate limiting
        self.RATELIMIT_DEFAULT = "1000 per hour"
        
        # Logging
        self.LOG_LEVEL = self.env.str('LOG_LEVEL', 'DEBUG')
        self.LOG_FORMAT = self.env.str('LOG_FORMAT', 'console')


class TestingConfig(Config):
    """Testing environment configuration."""
    
    def __init__(self):
        super().__init__()
        
        # Override testing-specific settings
        self.TESTING = True
        self.SECRET_KEY = 'testing-secret-key'
        self.WTF_CSRF_ENABLED = False
        
        # Testing paths (use temp directories)
        self.UPLOAD_FOLDER = Path('test_uploads')
        self.RESULTS_FOLDER = Path('test_results')
        self.TEMP_FOLDER = Path('test_temp')
        
        # In-memory storage for testing
        self.RATELIMIT_STORAGE_URL = "memory://"
        self.REDIS_URL = "redis://localhost:6379/15"  # Use different DB for tests
        
        # Disable external services
        self.VIRUS_SCANNING_ENABLED = False
        self.PROMETHEUS_ENABLED = False
        
        # Fast cleanup for testing
        self.FILE_CLEANUP_INTERVAL = 1  # 1 second
        self.FILE_RETENTION_DAYS = 0  # Immediate cleanup


class ProductionConfig(Config):
    """Production environment configuration."""
    
    def __init__(self):
        super().__init__()
        
        # Required environment variables for production
        self.SECRET_KEY = self.env.str('SECRET_KEY')
        
        # Production Flask settings
        self.DEBUG = False
        self.TESTING = False
        
        # File upload settings
        self.MAX_CONTENT_LENGTH = self.env.int('MAX_CONTENT_LENGTH', 100 * 1024 * 1024)
        self.UPLOAD_FOLDER = Path(self.env.str('UPLOAD_FOLDER', '/app/uploads'))
        self.RESULTS_FOLDER = Path(self.env.str('RESULTS_FOLDER', '/app/results'))
        self.TEMP_FOLDER = Path(self.env.str('TEMP_FOLDER', '/app/temp'))
        
        # Security settings
        self.WTF_CSRF_ENABLED = True
        self.SESSION_COOKIE_SECURE = True
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = 'Strict'
        
        # Rate limiting with Redis
        self.RATELIMIT_STORAGE_URL = self.env.str(
            'RATELIMIT_STORAGE_URL', 
            'redis://localhost:6379/1'
        )
        self.RATELIMIT_DEFAULT = self.env.str('RATELIMIT_DEFAULT', '100 per hour')
        
        # File security
        self.VIRUS_SCANNING_ENABLED = self.env.bool('VIRUS_SCANNING_ENABLED', True)
        self.QUARANTINE_FOLDER = Path(self.env.str('QUARANTINE_FOLDER', '/app/quarantine'))
        self.FILE_CLEANUP_INTERVAL = self.env.int('FILE_CLEANUP_INTERVAL', 3600)
        self.FILE_RETENTION_DAYS = self.env.int('FILE_RETENTION_DAYS', 7)
        self.TEMP_FILE_RETENTION_HOURS = self.env.int('TEMP_FILE_RETENTION_HOURS', 24)
        
        # Logging and monitoring
        self.LOG_LEVEL = self.env.str('LOG_LEVEL', 'INFO')
        self.LOG_FORMAT = self.env.str('LOG_FORMAT', 'json')
        self.SENTRY_DSN = self.env.str('SENTRY_DSN', None)
        
        # Database
        self.DATABASE_URL = self.env.str('DATABASE_URL', None)
        
        # Redis
        self.REDIS_URL = self.env.str('REDIS_URL', 'redis://localhost:6379/0')
        
        # Monitoring
        self.PROMETHEUS_ENABLED = self.env.bool('PROMETHEUS_ENABLED', True)
    
    def validate(self) -> List[str]:
        """Enhanced validation for production environment."""
        errors = super().validate()
        
        # Additional production validations
        if not self.DATABASE_URL and self.RATELIMIT_STORAGE_URL.startswith('redis://'):
            # Redis is required for production rate limiting
            try:
                import redis
                r = redis.from_url(self.REDIS_URL)
                r.ping()
            except Exception as e:
                errors.append(f"Cannot connect to Redis: {e}")
        
        if self.SENTRY_DSN:
            try:
                from urllib.parse import urlparse
                parsed = urlparse(self.SENTRY_DSN)
                if not parsed.scheme or not parsed.netloc:
                    errors.append("Invalid SENTRY_DSN format")
            except Exception:
                errors.append("Invalid SENTRY_DSN")
        
        return errors


def create_config() -> Config:
    """Create and validate configuration for the current environment."""
    config = Config.from_env()
    
    # Validate configuration
    errors = config.validate()
    if errors:
        logger.error("Configuration validation failed", errors=errors)
        for error in errors:
            print(f"Config Error: {error}")
        raise ValueError("Invalid configuration")
    
    logger.info("Configuration loaded successfully", env=os.getenv('FLASK_ENV', 'development'))
    return config


# Global configuration instance
config = create_config()