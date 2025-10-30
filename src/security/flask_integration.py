"""
Flask integration for secure file handling and cleanup system.

This module provides Flask application integration for the security components.
"""

import atexit
from flask import Flask, request, current_app
from werkzeug.utils import secure_filename
import structlog

from .secure_file_handler import create_secure_file_handler
from .temp_file_manager import create_secure_temp_manager
from .file_validator import create_file_validator

logger = structlog.get_logger()


class SecureFileHandlingExtension:
    """Flask extension for secure file handling."""
    
    def __init__(self, app: Flask = None):
        """Initialize the extension."""
        self.app = app
        self.file_handler = None
        self.temp_manager = None
        self.file_validator = None
        
        if app is not None:
            self.init_app(app)
    
    def init_app(self, app: Flask):
        """Initialize the extension with Flask app."""
        self.app = app
        
        # Create security components
        self.file_handler = create_secure_file_handler(app.config)
        self.temp_manager = create_secure_temp_manager(app.config)
        self.file_validator = create_file_validator(app.config)
        
        # Store in app context
        app.secure_file_handler = self.file_handler
        app.secure_temp_manager = self.temp_manager
        app.file_validator = self.file_validator
        
        # Register teardown handler
        app.teardown_appcontext(self._teardown)
        
        # Register shutdown handler
        atexit.register(self._shutdown)
        
        logger.info("Secure file handling extension initialized")
    
    def _teardown(self, exception):
        """Cleanup on request teardown."""
        # Clean up any expired temp files periodically
        if hasattr(self.temp_manager, 'cleanup_expired_temps'):
            try:
                retention_hours = getattr(self.app.config, 'TEMP_FILE_RETENTION_HOURS', 24)
                self.temp_manager.cleanup_expired_temps(retention_hours)
            except Exception as e:
                logger.error("Error during temp file cleanup", error=str(e))
    
    def _shutdown(self):
        """Cleanup on application shutdown."""
        if self.file_handler:
            try:
                self.file_handler.shutdown()
            except Exception as e:
                logger.error("Error shutting down file handler", error=str(e))
        
        if self.temp_manager:
            try:
                self.temp_manager.shutdown()
            except Exception as e:
                logger.error("Error shutting down temp manager", error=str(e))
        
        logger.info("Secure file handling extension shutdown complete")


def get_file_handler():
    """Get the secure file handler from current app context."""
    return getattr(current_app, 'secure_file_handler', None)


def get_temp_manager():
    """Get the secure temp manager from current app context."""
    return getattr(current_app, 'secure_temp_manager', None)


def get_file_validator():
    """Get the file validator from current app context."""
    return getattr(current_app, 'file_validator', None)


def validate_and_save_upload(file_storage, file_id: str = None):
    """
    Validate and securely save an uploaded file.
    
    Args:
        file_storage: Flask FileStorage object
        file_id: Optional file identifier
        
    Returns:
        Dictionary with file information or None if validation failed
        
    Raises:
        Exception: If validation fails or file cannot be saved
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("No file provided")
    
    # Get security components
    file_validator = get_file_validator()
    file_handler = get_file_handler()
    
    if not file_validator or not file_handler:
        raise RuntimeError("Security components not initialized")
    
    # Create temporary file for validation
    temp_manager = get_temp_manager()
    if not temp_manager:
        raise RuntimeError("Temp manager not initialized")
    
    try:
        # Save to temporary file for validation
        with temp_manager.temp_file(suffix='.tmp') as temp_file:
            # Save the uploaded file to temp location
            file_storage.save(temp_file.name)
            
            # Validate the file
            validation_result = file_validator.validate_file(
                temp_file.path,
                file_storage.filename
            )
            
            if not validation_result['is_valid']:
                # File failed validation
                logger.warning("File validation failed",
                             filename=file_storage.filename,
                             errors=validation_result.get('errors', []))
                raise ValueError(f"File validation failed: {', '.join(validation_result.get('errors', []))}")
            
            # File is valid, save it securely
            # Reset file pointer
            with open(temp_file.name, 'rb') as validated_file:
                file_info = file_handler.save_upload_file(
                    validated_file,
                    file_storage.filename,
                    file_id
                )
            
            logger.info("File validated and saved",
                       file_id=file_info['file_id'],
                       filename=file_storage.filename,
                       size=file_info['size'])
            
            return file_info
            
    except Exception as e:
        logger.error("Failed to validate and save upload",
                    filename=file_storage.filename,
                    error=str(e))
        raise


def create_secure_result_file(file_path, result_type: str, parent_file_id: str):
    """
    Create a secure result file with tracking.
    
    Args:
        file_path: Path to the result file to save
        result_type: Type of result (csv, json, report, etc.)
        parent_file_id: ID of the parent file that generated this result
        
    Returns:
        Dictionary with result file information
    """
    file_handler = get_file_handler()
    if not file_handler:
        raise RuntimeError("File handler not initialized")
    
    return file_handler.save_result_file(file_path, result_type, parent_file_id)


def cleanup_file(file_id: str) -> bool:
    """
    Manually cleanup a tracked file.
    
    Args:
        file_id: ID of the file to cleanup
        
    Returns:
        True if successful, False otherwise
    """
    file_handler = get_file_handler()
    if not file_handler:
        return False
    
    return file_handler.delete_file(file_id)


def protect_file_from_cleanup(file_id: str):
    """
    Protect a file from automatic cleanup.
    
    Args:
        file_id: ID of the file to protect
    """
    file_handler = get_file_handler()
    if file_handler:
        file_handler.protect_file_from_cleanup(file_id)


def enable_file_cleanup(file_id: str):
    """
    Re-enable cleanup for a protected file.
    
    Args:
        file_id: ID of the file to enable cleanup for
    """
    file_handler = get_file_handler()
    if file_handler:
        file_handler.enable_file_cleanup(file_id)


def get_storage_statistics():
    """
    Get storage statistics.
    
    Returns:
        Dictionary with storage statistics
    """
    file_handler = get_file_handler()
    temp_manager = get_temp_manager()
    
    stats = {
        'file_storage': {},
        'temp_storage': {}
    }
    
    if file_handler:
        try:
            stats['file_storage'] = file_handler.get_storage_stats()
        except Exception as e:
            logger.error("Failed to get file storage stats", error=str(e))
    
    if temp_manager:
        try:
            stats['temp_storage'] = temp_manager.get_temp_stats()
        except Exception as e:
            logger.error("Failed to get temp storage stats", error=str(e))
    
    return stats


def mark_file_accessed(file_id: str):
    """
    Mark a file as recently accessed to delay cleanup.
    
    Args:
        file_id: ID of the file that was accessed
    """
    file_handler = get_file_handler()
    if file_handler:
        file_handler.mark_file_accessed(file_id)