"""
Secure file handling and cleanup system for IFC Walls application.

This module provides secure file storage, automatic cleanup, and lifecycle management.
"""

import os
import shutil
import tempfile
import threading
import time
import schedule
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import structlog

logger = structlog.get_logger()


class SecureFileHandler:
    """Secure file handler with automatic cleanup and lifecycle management."""
    
    def __init__(self, config):
        """Initialize secure file handler."""
        self.config = config
        self.upload_folder = Path(config.UPLOAD_FOLDER)
        self.results_folder = Path(config.RESULTS_FOLDER)
        self.quarantine_folder = Path(config.QUARANTINE_FOLDER)
        
        # File tracking
        self._file_registry = {}  # file_id -> FileTracker
        self._registry_lock = threading.RLock()
        
        # Cleanup scheduler
        self._cleanup_scheduler = schedule.Scheduler()
        self._cleanup_thread = None
        self._stop_cleanup = threading.Event()
        
        # Initialize directories
        self._ensure_directories()
        
        # Start cleanup scheduler
        self._setup_cleanup_schedule()
        self._start_cleanup_thread()
        
        logger.info("Secure file handler initialized", 
                   upload_folder=str(self.upload_folder),
                   results_folder=str(self.results_folder))
    
    def _ensure_directories(self):
        """Ensure all required directories exist with proper permissions."""
        directories = [
            self.upload_folder,
            self.results_folder,
            self.quarantine_folder
        ]
        
        for directory in directories:
            try:
                directory.mkdir(parents=True, exist_ok=True)
                
                # Set restrictive permissions (owner read/write only)
                os.chmod(directory, 0o700)
                
                logger.debug("Directory created/verified", path=str(directory))
            except Exception as e:
                logger.error("Failed to create directory", path=str(directory), error=str(e))
                raise
    
    def _setup_cleanup_schedule(self):
        """Set up automatic cleanup schedule."""
        # Schedule cleanup based on configuration
        cleanup_interval = self.config.FILE_CLEANUP_INTERVAL
        
        if cleanup_interval >= 3600:  # 1 hour or more
            # Schedule hourly cleanup
            self._cleanup_scheduler.every().hour.do(self._run_cleanup)
        elif cleanup_interval >= 300:  # 5 minutes or more
            # Schedule every 30 minutes
            self._cleanup_scheduler.every(30).minutes.do(self._run_cleanup)
        else:
            # Schedule every 5 minutes for frequent cleanup
            self._cleanup_scheduler.every(5).minutes.do(self._run_cleanup)
        
        logger.info("Cleanup schedule configured", interval_seconds=cleanup_interval)
    
    def _start_cleanup_thread(self):
        """Start the cleanup scheduler thread."""
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            return
        
        def cleanup_worker():
            """Worker thread for running scheduled cleanup."""
            while not self._stop_cleanup.wait(30):  # Check every 30 seconds
                self._cleanup_scheduler.run_pending()
        
        self._cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
        self._cleanup_thread.start()
        logger.info("Cleanup thread started")
    
    def generate_secure_filename(self, original_filename: str, file_id: str = None) -> str:
        """Generate a secure filename with optional file ID prefix."""
        # Sanitize the original filename
        secure_name = secure_filename(original_filename)
        
        # Add timestamp and file ID for uniqueness
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if file_id:
            # Include file ID in filename
            filename_parts = [timestamp, file_id[:8], secure_name]
        else:
            filename_parts = [timestamp, secure_name]
        
        return "_".join(filename_parts)
    
    def save_upload_file(self, file_data, original_filename: str, file_id: str = None) -> Dict[str, str]:
        """
        Securely save uploaded file with tracking.
        
        Args:
            file_data: File data (werkzeug FileStorage or file-like object)
            original_filename: Original filename from upload
            file_id: Optional file identifier for tracking
            
        Returns:
            Dictionary with file information:
            - file_id: Unique file identifier
            - file_path: Path to saved file
            - original_name: Original filename
            - secure_name: Secured filename used for storage
            - size: File size in bytes
            - timestamp: Upload timestamp
        """
        try:
            # Generate secure filename
            secure_name = self.generate_secure_filename(original_filename, file_id)
            file_path = self.upload_folder / secure_name
            
            # Generate file ID if not provided
            if not file_id:
                import uuid
                file_id = str(uuid.uuid4())
            
            # Save file securely
            if hasattr(file_data, 'save'):
                # werkzeug FileStorage object
                file_data.save(str(file_path))
            else:
                # File-like object
                with open(file_path, 'wb') as f:
                    shutil.copyfileobj(file_data, f)
            
            # Set restrictive file permissions
            os.chmod(file_path, 0o600)  # Owner read/write only
            
            # Get file stats
            file_stats = file_path.stat()
            file_size = file_stats.st_size
            
            # Create file tracker
            file_info = {
                'file_id': file_id,
                'file_path': str(file_path),
                'original_name': original_filename,
                'secure_name': secure_name,
                'size': file_size,
                'timestamp': datetime.now(),
                'last_accessed': datetime.now(),
                'type': 'upload',
                'cleanup_eligible': True
            }
            
            # Register file for tracking
            with self._registry_lock:
                self._file_registry[file_id] = FileTracker(file_info)
            
            logger.info("File saved securely", 
                       file_id=file_id,
                       original_name=original_filename,
                       secure_name=secure_name,
                       size=file_size)
            
            return file_info
            
        except Exception as e:
            logger.error("Failed to save upload file", 
                        filename=original_filename, 
                        error=str(e))
            raise
    
    def save_result_file(self, file_path: Path, result_type: str, file_id: str) -> Dict[str, str]:
        """
        Save a result file with tracking.
        
        Args:
            file_path: Path to the result file
            result_type: Type of result (csv, json, report, etc.)
            file_id: Associated file ID
            
        Returns:
            Dictionary with result file information
        """
        try:
            # Generate secure filename for result
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            result_filename = f"{timestamp}_{file_id[:8]}_{result_type}{file_path.suffix}"
            result_path = self.results_folder / result_filename
            
            # Copy file to results folder
            shutil.copy2(str(file_path), str(result_path))
            
            # Set restrictive permissions
            os.chmod(result_path, 0o600)
            
            # Get file stats
            file_stats = result_path.stat()
            
            # Create result file info
            result_info = {
                'file_id': f"{file_id}_result_{result_type}",
                'file_path': str(result_path),
                'original_name': f"{file_id}_{result_type}{file_path.suffix}",
                'secure_name': result_filename,
                'size': file_stats.st_size,
                'timestamp': datetime.now(),
                'last_accessed': datetime.now(),
                'type': 'result',
                'result_type': result_type,
                'parent_file_id': file_id,
                'cleanup_eligible': True
            }
            
            # Register result file
            with self._registry_lock:
                self._file_registry[result_info['file_id']] = FileTracker(result_info)
            
            logger.info("Result file saved", 
                       file_id=result_info['file_id'],
                       result_type=result_type,
                       size=file_stats.st_size)
            
            return result_info
            
        except Exception as e:
            logger.error("Failed to save result file", 
                        file_path=str(file_path),
                        result_type=result_type,
                        error=str(e))
            raise
    
    def get_file_info(self, file_id: str) -> Optional[Dict[str, str]]:
        """Get information about a tracked file."""
        with self._registry_lock:
            tracker = self._file_registry.get(file_id)
            if tracker:
                tracker.update_access_time()
                return tracker.info.copy()
            return None
    
    def mark_file_accessed(self, file_id: str):
        """Mark a file as recently accessed to delay cleanup."""
        with self._registry_lock:
            tracker = self._file_registry.get(file_id)
            if tracker:
                tracker.update_access_time()
                logger.debug("File access updated", file_id=file_id)
    
    def protect_file_from_cleanup(self, file_id: str):
        """Protect a file from automatic cleanup."""
        with self._registry_lock:
            tracker = self._file_registry.get(file_id)
            if tracker:
                tracker.info['cleanup_eligible'] = False
                logger.info("File protected from cleanup", file_id=file_id)
    
    def enable_file_cleanup(self, file_id: str):
        """Re-enable cleanup for a previously protected file."""
        with self._registry_lock:
            tracker = self._file_registry.get(file_id)
            if tracker:
                tracker.info['cleanup_eligible'] = True
                logger.info("File cleanup re-enabled", file_id=file_id)
    
    def delete_file(self, file_id: str) -> bool:
        """Manually delete a tracked file."""
        try:
            with self._registry_lock:
                tracker = self._file_registry.get(file_id)
                if not tracker:
                    logger.warning("File not found in registry", file_id=file_id)
                    return False
                
                file_path = Path(tracker.info['file_path'])
                
                # Remove file
                if file_path.exists():
                    file_path.unlink()
                    logger.info("File deleted manually", 
                               file_id=file_id,
                               path=str(file_path))
                
                # Remove from registry
                del self._file_registry[file_id]
                
                return True
                
        except Exception as e:
            logger.error("Failed to delete file", file_id=file_id, error=str(e))
            return False
    
    def _run_cleanup(self):
        """Run file cleanup process."""
        try:
            logger.info("Starting file cleanup")
            
            retention_days = self.config.FILE_RETENTION_DAYS
            cutoff_time = datetime.now() - timedelta(days=retention_days)
            
            cleanup_count = 0
            total_size_freed = 0
            
            with self._registry_lock:
                # Get list of files to clean up
                files_to_cleanup = []
                
                for file_id, tracker in list(self._file_registry.items()):
                    if not tracker.info['cleanup_eligible']:
                        continue
                    
                    # Check if file has expired
                    last_access = tracker.info.get('last_accessed', tracker.info['timestamp'])
                    
                    if last_access < cutoff_time:
                        files_to_cleanup.append((file_id, tracker))
            
            # Perform cleanup outside the lock
            for file_id, tracker in files_to_cleanup:
                try:
                    file_path = Path(tracker.info['file_path'])
                    file_size = tracker.info.get('size', 0)
                    
                    if file_path.exists():
                        file_path.unlink()
                        total_size_freed += file_size
                        cleanup_count += 1
                        
                        logger.debug("File cleaned up",
                                   file_id=file_id,
                                   path=str(file_path),
                                   age_days=(datetime.now() - tracker.info['last_accessed']).days)
                    
                    # Remove from registry
                    with self._registry_lock:
                        self._file_registry.pop(file_id, None)
                        
                except Exception as e:
                    logger.error("Failed to cleanup file", file_id=file_id, error=str(e))
            
            if cleanup_count > 0:
                logger.info("File cleanup completed",
                           files_cleaned=cleanup_count,
                           size_freed_mb=round(total_size_freed / (1024 * 1024), 2))
            else:
                logger.debug("No files required cleanup")
                
        except Exception as e:
            logger.error("File cleanup failed", error=str(e))
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        try:
            stats = {
                'upload_folder': self._get_folder_stats(self.upload_folder),
                'results_folder': self._get_folder_stats(self.results_folder),
                'quarantine_folder': self._get_folder_stats(self.quarantine_folder),
                'tracked_files': len(self._file_registry),
                'cleanup_eligible': 0,
                'protected_files': 0
            }
            
            with self._registry_lock:
                for tracker in self._file_registry.values():
                    if tracker.info['cleanup_eligible']:
                        stats['cleanup_eligible'] += 1
                    else:
                        stats['protected_files'] += 1
            
            return stats
            
        except Exception as e:
            logger.error("Failed to get storage stats", error=str(e))
            return {}
    
    def _get_folder_stats(self, folder_path: Path) -> Dict[str, Any]:
        """Get statistics for a folder."""
        try:
            if not folder_path.exists():
                return {'files': 0, 'total_size': 0, 'total_size_mb': 0}
            
            file_count = 0
            total_size = 0
            
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    file_count += 1
                    total_size += file_path.stat().st_size
            
            return {
                'files': file_count,
                'total_size': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2)
            }
            
        except Exception as e:
            logger.error("Failed to get folder stats", folder=str(folder_path), error=str(e))
            return {'files': 0, 'total_size': 0, 'total_size_mb': 0}
    
    def shutdown(self):
        """Shutdown the file handler and cleanup resources."""
        logger.info("Shutting down secure file handler")
        
        # Stop cleanup thread
        self._stop_cleanup.set()
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            self._cleanup_thread.join(timeout=5)
        
        # Run final cleanup
        self._run_cleanup()
        
        logger.info("Secure file handler shutdown complete")


class FileTracker:
    """Track file information and access patterns."""
    
    def __init__(self, file_info: Dict[str, Any]):
        """Initialize file tracker."""
        self.info = file_info
        self._access_lock = threading.RLock()
    
    def update_access_time(self):
        """Update the last accessed time."""
        with self._access_lock:
            self.info['last_accessed'] = datetime.now()


def create_secure_file_handler(config) -> SecureFileHandler:
    """Create and return a configured secure file handler."""
    return SecureFileHandler(config)