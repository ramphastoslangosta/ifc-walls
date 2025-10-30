#!/usr/bin/env python3
"""
WSGI entry point for IFC Walls application.

This module provides the WSGI application callable for production deployment.
"""

import os
import sys
from pathlib import Path

# Add the src directory to the Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

# Set environment variables before importing Flask
os.environ.setdefault('FLASK_ENV', 'production')

# Import configuration first
from config import config

# Configure logging for production
import structlog
import logging
import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

# Configure structured logging
if config.LOG_FORMAT == 'json':
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, config.LOG_LEVEL.upper()),
    )
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
else:
    # Console logging for development
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=getattr(logging, config.LOG_LEVEL.upper()),
    )
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

logger = structlog.get_logger()

# Configure Sentry for error tracking
if config.SENTRY_DSN:
    sentry_logging = LoggingIntegration(
        level=logging.INFO,        # Capture info and above as breadcrumbs
        event_level=logging.ERROR  # Send errors as events
    )
    
    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        integrations=[
            FlaskIntegration(transaction_style='endpoint'),
            sentry_logging,
        ],
        traces_sample_rate=0.1,  # 10% of transactions for performance monitoring
        environment=os.getenv('FLASK_ENV', 'production'),
        release=f"{config.APP_NAME}@{config.APP_VERSION}",
    )
    logger.info("Sentry error tracking initialized")

# Import and create the Flask application
try:
    from production_app import create_app
    application = create_app(config)
    logger.info("IFC Walls application created successfully", 
                app_name=config.APP_NAME, 
                version=config.APP_VERSION)
    
    # Validate application in production
    if not config.DEBUG:
        with application.app_context():
            # Perform basic health checks
            try:
                # Test database connection if configured
                if hasattr(application, 'db'):
                    application.db.engine.execute('SELECT 1')
                    logger.info("Database connection verified")
                
                # Test Redis connection if configured
                if hasattr(application, 'redis'):
                    application.redis.ping()
                    logger.info("Redis connection verified")
                    
            except Exception as e:
                logger.error("Application health check failed", error=str(e))
                # Don't fail startup, but log the issue
                
except Exception as e:
    logger.error("Failed to create application", error=str(e))
    raise


def health_check():
    """Simple health check endpoint for load balancers."""
    return "OK", 200


# Add health check route
application.add_url_rule('/health', 'health_check', health_check)

# Ensure application is available for WSGI servers
if __name__ == "__main__":
    # This is only for development testing
    logger.warning("Running Flask development server - not for production use!")
    application.run(
        host='0.0.0.0',
        port=int(os.getenv('PORT', 5000)),
        debug=config.DEBUG
    )