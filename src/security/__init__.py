"""
Security module for IFC Walls application.

This module provides secure file handling, validation, and cleanup capabilities.
"""

from .file_validator import IFCFileValidator as FileValidator, create_file_validator
from .secure_file_handler import SecureFileHandler, create_secure_file_handler
from .temp_file_manager import SecureTempFileManager, create_secure_temp_manager
from .flask_integration import (
    SecureFileHandlingExtension,
    validate_and_save_upload,
    create_secure_result_file,
    cleanup_file,
    protect_file_from_cleanup,
    enable_file_cleanup,
    get_storage_statistics,
    mark_file_accessed
)

__all__ = [
    'FileValidator',
    'SecureFileHandler',
    'SecureTempFileManager',
    'SecureFileHandlingExtension',
    'create_file_validator',
    'create_secure_file_handler',
    'create_secure_temp_manager',
    'validate_and_save_upload',
    'create_secure_result_file',
    'cleanup_file',
    'protect_file_from_cleanup',
    'enable_file_cleanup',
    'get_storage_statistics',
    'mark_file_accessed',
]
