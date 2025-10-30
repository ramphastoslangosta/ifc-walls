"""
Secure temporary file manager for IFC Walls application.

This module provides secure temporary file creation and management during processing operations.
"""

import os
import tempfile
import shutil
import threading
import atexit
from pathlib import Path
from typing import Dict, List, Optional, Union, ContextManager
from datetime import datetime, timedelta
from contextlib import contextmanager
import structlog

logger = structlog.get_logger()


class SecureTempFileManager:
    """Secure temporary file manager with automatic cleanup."""
    
    def __init__(self, config):
        """Initialize secure temporary file manager."""
        self.config = config
        self.temp_root = Path(config.TEMP_FOLDER) if hasattr(config, 'TEMP_FOLDER') else Path(tempfile.gettempdir()) / 'ifc_walls'
        
        # Active temporary files tracking
        self._active_temps = {}  # temp_id -> TempFileInfo
        self._temp_lock = threading.RLock()
        
        # Cleanup tracking
        self._cleanup_registered = False
        
        # Initialize temp directory
        self._ensure_temp_directory()
        
        # Register cleanup
        self._register_cleanup()
        
        logger.info("Secure temp file manager initialized", temp_root=str(self.temp_root))
    
    def _ensure_temp_directory(self):
        """Ensure temporary directory exists with proper permissions."""
        try:
            self.temp_root.mkdir(parents=True, exist_ok=True)
            
            # Set restrictive permissions (owner read/write/execute only)
            os.chmod(self.temp_root, 0o700)
            
            logger.debug("Temp directory created/verified", path=str(self.temp_root))
            
        except Exception as e:
            logger.error("Failed to create temp directory", path=str(self.temp_root), error=str(e))
            raise
    
    def _register_cleanup(self):
        """Register cleanup function to run at exit."""
        if not self._cleanup_registered:
            atexit.register(self._cleanup_all_temps)
            self._cleanup_registered = True
            logger.debug("Cleanup registered for exit")
    
    def create_temp_file(self, suffix: str = None, prefix: str = None, text: bool = False) -> 'SecureTempFile':
        """
        Create a secure temporary file.
        
        Args:
            suffix: File suffix/extension
            prefix: File prefix
            text: If True, open in text mode; otherwise binary mode
            
        Returns:
            SecureTempFile object for secure file operations
        """
        try:
            # Generate unique temp ID
            import uuid
            temp_id = str(uuid.uuid4())
            
            # Create secure temporary file
            fd, temp_path = tempfile.mkstemp(
                suffix=suffix,
                prefix=prefix,
                dir=str(self.temp_root),
                text=text
            )
            
            # Set restrictive permissions
            os.chmod(temp_path, 0o600)  # Owner read/write only
            
            # Create temp file info
            temp_info = TempFileInfo(
                temp_id=temp_id,
                file_path=Path(temp_path),
                file_descriptor=fd,
                created_at=datetime.now(),
                is_text=text,
                manager=self
            )
            
            # Track the temporary file
            with self._temp_lock:
                self._active_temps[temp_id] = temp_info
            
            logger.debug("Temporary file created", 
                        temp_id=temp_id,
                        path=str(temp_path))
            
            return SecureTempFile(temp_info)
            
        except Exception as e:
            logger.error("Failed to create temporary file", error=str(e))
            raise
    
    def create_temp_directory(self, prefix: str = None) -> 'SecureTempDirectory':
        """
        Create a secure temporary directory.
        
        Args:
            prefix: Directory prefix
            
        Returns:
            SecureTempDirectory object for secure directory operations
        """
        try:
            # Generate unique temp ID
            import uuid
            temp_id = str(uuid.uuid4())
            
            # Create secure temporary directory
            temp_path = tempfile.mkdtemp(
                prefix=prefix,
                dir=str(self.temp_root)
            )
            
            # Set restrictive permissions
            os.chmod(temp_path, 0o700)  # Owner read/write/execute only
            
            # Create temp directory info
            temp_info = TempDirectoryInfo(
                temp_id=temp_id,
                dir_path=Path(temp_path),
                created_at=datetime.now(),
                manager=self
            )
            
            # Track the temporary directory
            with self._temp_lock:
                self._active_temps[temp_id] = temp_info
            
            logger.debug("Temporary directory created",
                        temp_id=temp_id,
                        path=str(temp_path))
            
            return SecureTempDirectory(temp_info)
            
        except Exception as e:
            logger.error("Failed to create temporary directory", error=str(e))
            raise
    
    @contextmanager
    def temp_file(self, suffix: str = None, prefix: str = None, text: bool = False):
        """
        Context manager for temporary file that automatically cleans up.
        
        Args:
            suffix: File suffix/extension
            prefix: File prefix
            text: If True, open in text mode; otherwise binary mode
            
        Yields:
            SecureTempFile object
        """
        temp_file = self.create_temp_file(suffix=suffix, prefix=prefix, text=text)
        try:
            yield temp_file
        finally:
            temp_file.cleanup()
    
    @contextmanager
    def temp_directory(self, prefix: str = None):
        """
        Context manager for temporary directory that automatically cleans up.
        
        Args:
            prefix: Directory prefix
            
        Yields:
            SecureTempDirectory object
        """
        temp_dir = self.create_temp_directory(prefix=prefix)
        try:
            yield temp_dir
        finally:
            temp_dir.cleanup()
    
    def cleanup_temp(self, temp_id: str) -> bool:
        """
        Clean up a specific temporary file/directory.
        
        Args:
            temp_id: Temporary file/directory ID
            
        Returns:
            True if cleanup successful, False otherwise
        """
        try:
            with self._temp_lock:
                temp_info = self._active_temps.get(temp_id)
                if not temp_info:
                    logger.warning("Temp not found for cleanup", temp_id=temp_id)
                    return False
                
                # Perform cleanup
                success = temp_info.cleanup()
                
                if success:
                    # Remove from tracking
                    del self._active_temps[temp_id]
                    logger.debug("Temp cleaned up successfully", temp_id=temp_id)
                else:
                    logger.warning("Temp cleanup failed", temp_id=temp_id)
                
                return success
                
        except Exception as e:
            logger.error("Failed to cleanup temp", temp_id=temp_id, error=str(e))
            return False
    
    def _cleanup_all_temps(self):
        """Clean up all active temporary files and directories."""
        logger.info("Cleaning up all temporary files")
        
        cleanup_count = 0
        with self._temp_lock:
            temp_ids = list(self._active_temps.keys())
        
        for temp_id in temp_ids:
            if self.cleanup_temp(temp_id):
                cleanup_count += 1
        
        logger.info("Temp cleanup completed", cleaned_count=cleanup_count)
    
    def cleanup_expired_temps(self, max_age_hours: int = 24):
        """
        Clean up temporary files/directories older than specified age.
        
        Args:
            max_age_hours: Maximum age in hours before cleanup
        """
        try:
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            expired_temps = []
            
            with self._temp_lock:
                for temp_id, temp_info in self._active_temps.items():
                    if temp_info.created_at < cutoff_time:
                        expired_temps.append(temp_id)
            
            cleanup_count = 0
            for temp_id in expired_temps:
                if self.cleanup_temp(temp_id):
                    cleanup_count += 1
            
            if cleanup_count > 0:
                logger.info("Expired temps cleaned up", 
                           cleaned_count=cleanup_count,
                           max_age_hours=max_age_hours)
            
        except Exception as e:
            logger.error("Failed to cleanup expired temps", error=str(e))
    
    def get_temp_stats(self) -> Dict[str, Union[int, float]]:
        """Get statistics about active temporary files."""
        try:
            stats = {
                'active_files': 0,
                'active_directories': 0,
                'total_size_mb': 0.0,
                'oldest_age_hours': 0.0
            }
            
            now = datetime.now()
            total_size = 0
            oldest_age = timedelta(0)
            
            with self._temp_lock:
                for temp_info in self._active_temps.values():
                    if isinstance(temp_info, TempFileInfo):
                        stats['active_files'] += 1
                        if temp_info.file_path.exists():
                            total_size += temp_info.file_path.stat().st_size
                    elif isinstance(temp_info, TempDirectoryInfo):
                        stats['active_directories'] += 1
                        # Calculate directory size
                        if temp_info.dir_path.exists():
                            for file_path in temp_info.dir_path.rglob('*'):
                                if file_path.is_file():
                                    total_size += file_path.stat().st_size
                    
                    # Track oldest file
                    age = now - temp_info.created_at
                    if age > oldest_age:
                        oldest_age = age
            
            stats['total_size_mb'] = round(total_size / (1024 * 1024), 2)
            stats['oldest_age_hours'] = round(oldest_age.total_seconds() / 3600, 2)
            
            return stats
            
        except Exception as e:
            logger.error("Failed to get temp stats", error=str(e))
            return {}
    
    def shutdown(self):
        """Shutdown and cleanup all temporary files."""
        logger.info("Shutting down secure temp file manager")
        self._cleanup_all_temps()


class TempFileInfo:
    """Information about a temporary file."""
    
    def __init__(self, temp_id: str, file_path: Path, file_descriptor: int,
                 created_at: datetime, is_text: bool, manager):
        """Initialize temp file info."""
        self.temp_id = temp_id
        self.file_path = file_path
        self.file_descriptor = file_descriptor
        self.created_at = created_at
        self.is_text = is_text
        self.manager = manager
        self.cleaned_up = False
    
    def cleanup(self) -> bool:
        """Clean up the temporary file."""
        if self.cleaned_up:
            return True
        
        try:
            # Close file descriptor if still open
            if self.file_descriptor is not None:
                try:
                    os.close(self.file_descriptor)
                except OSError:
                    pass  # Already closed
                self.file_descriptor = None
            
            # Remove file
            if self.file_path.exists():
                self.file_path.unlink()
                logger.debug("Temp file removed", path=str(self.file_path))
            
            self.cleaned_up = True
            return True
            
        except Exception as e:
            logger.error("Failed to cleanup temp file", 
                        temp_id=self.temp_id,
                        path=str(self.file_path),
                        error=str(e))
            return False


class TempDirectoryInfo:
    """Information about a temporary directory."""
    
    def __init__(self, temp_id: str, dir_path: Path, created_at: datetime, manager):
        """Initialize temp directory info."""
        self.temp_id = temp_id
        self.dir_path = dir_path
        self.created_at = created_at
        self.manager = manager
        self.cleaned_up = False
    
    def cleanup(self) -> bool:
        """Clean up the temporary directory."""
        if self.cleaned_up:
            return True
        
        try:
            # Remove directory and all contents
            if self.dir_path.exists():
                shutil.rmtree(str(self.dir_path))
                logger.debug("Temp directory removed", path=str(self.dir_path))
            
            self.cleaned_up = True
            return True
            
        except Exception as e:
            logger.error("Failed to cleanup temp directory",
                        temp_id=self.temp_id,
                        path=str(self.dir_path),
                        error=str(e))
            return False


class SecureTempFile:
    """Secure temporary file wrapper."""
    
    def __init__(self, temp_info: TempFileInfo):
        """Initialize secure temp file."""
        self.temp_info = temp_info
        self._file_handle = None
    
    @property
    def path(self) -> Path:
        """Get the file path."""
        return self.temp_info.file_path
    
    @property
    def name(self) -> str:
        """Get the file path as string."""
        return str(self.temp_info.file_path)
    
    def open(self, mode: str = None):
        """Open the temporary file."""
        if self._file_handle is not None:
            return self._file_handle
        
        if mode is None:
            mode = 'w+' if self.temp_info.is_text else 'w+b'
        
        self._file_handle = open(self.temp_info.file_path, mode)
        return self._file_handle
    
    def write(self, data: Union[str, bytes]):
        """Write data to the temporary file."""
        with self.open() as f:
            f.write(data)
    
    def read(self) -> Union[str, bytes]:
        """Read data from the temporary file."""
        with self.open('r' if self.temp_info.is_text else 'rb') as f:
            return f.read()
    
    def close(self):
        """Close the file handle."""
        if self._file_handle:
            self._file_handle.close()
            self._file_handle = None
    
    def cleanup(self):
        """Clean up the temporary file."""
        self.close()
        self.temp_info.manager.cleanup_temp(self.temp_info.temp_id)
    
    def __enter__(self):
        """Enter context manager."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context manager."""
        self.cleanup()


class SecureTempDirectory:
    """Secure temporary directory wrapper."""
    
    def __init__(self, temp_info: TempDirectoryInfo):
        """Initialize secure temp directory."""
        self.temp_info = temp_info
    
    @property
    def path(self) -> Path:
        """Get the directory path."""
        return self.temp_info.dir_path
    
    @property
    def name(self) -> str:
        """Get the directory path as string."""
        return str(self.temp_info.dir_path)
    
    def create_file(self, filename: str, content: Union[str, bytes] = None) -> Path:
        """Create a file within the temporary directory."""
        file_path = self.temp_info.dir_path / filename
        
        # Set restrictive permissions
        with open(file_path, 'wb' if isinstance(content, bytes) else 'w') as f:
            if content is not None:
                f.write(content)
        
        os.chmod(file_path, 0o600)
        return file_path
    
    def create_subdirectory(self, dirname: str) -> Path:
        """Create a subdirectory within the temporary directory."""
        subdir_path = self.temp_info.dir_path / dirname
        subdir_path.mkdir(parents=True, exist_ok=True)
        os.chmod(subdir_path, 0o700)
        return subdir_path
    
    def cleanup(self):
        """Clean up the temporary directory."""
        self.temp_info.manager.cleanup_temp(self.temp_info.temp_id)
    
    def __enter__(self):
        """Enter context manager."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context manager."""
        self.cleanup()


def create_secure_temp_manager(config) -> SecureTempFileManager:
    """Create and return a configured secure temp file manager."""
    return SecureTempFileManager(config)