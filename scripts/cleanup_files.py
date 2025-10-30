#!/usr/bin/env python3
"""
File cleanup and maintenance script for IFC Walls application.

This script provides manual file cleanup and maintenance operations.
"""

import os
import sys
import argparse
import shutil
from pathlib import Path
from datetime import datetime, timedelta

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from config import create_config
from security import create_secure_file_handler, create_secure_temp_manager
import structlog

# Configure basic logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="ISO"),
        structlog.processors.add_log_level,
        structlog.dev.ConsoleRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(20),  # INFO level
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


def cleanup_old_files(config, max_age_days: int, dry_run: bool = False):
    """Clean up files older than specified age."""
    logger.info("Starting file cleanup", max_age_days=max_age_days, dry_run=dry_run)
    
    cutoff_time = datetime.now() - timedelta(days=max_age_days)
    total_files = 0
    total_size = 0
    
    folders_to_clean = [
        (config.UPLOAD_FOLDER, "uploads"),
        (config.RESULTS_FOLDER, "results"),
        (config.TEMP_FOLDER, "temp"),
    ]
    
    if config.VIRUS_SCANNING_ENABLED:
        folders_to_clean.append((config.QUARANTINE_FOLDER, "quarantine"))
    
    for folder_path, folder_name in folders_to_clean:
        if not folder_path.exists():
            logger.info(f"Folder does not exist, skipping", folder=folder_name, path=str(folder_path))
            continue
            
        logger.info(f"Cleaning {folder_name} folder", path=str(folder_path))
        
        folder_files = 0
        folder_size = 0
        
        try:
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    file_stat = file_path.stat()
                    file_modified = datetime.fromtimestamp(file_stat.st_mtime)
                    
                    if file_modified < cutoff_time:
                        file_size = file_stat.st_size
                        
                        logger.debug("File eligible for cleanup",
                                   file=str(file_path),
                                   age_days=(datetime.now() - file_modified).days,
                                   size_mb=round(file_size / (1024 * 1024), 2))
                        
                        if not dry_run:
                            try:
                                file_path.unlink()
                                logger.debug("File deleted", file=str(file_path))
                            except Exception as e:
                                logger.error("Failed to delete file", file=str(file_path), error=str(e))
                                continue
                        
                        folder_files += 1
                        folder_size += file_size
        
        except Exception as e:
            logger.error(f"Error cleaning {folder_name} folder", error=str(e))
            continue
        
        total_files += folder_files
        total_size += folder_size
        
        if folder_files > 0:
            logger.info(f"Cleaned {folder_name} folder",
                       files_cleaned=folder_files,
                       size_freed_mb=round(folder_size / (1024 * 1024), 2))
        else:
            logger.info(f"No files to clean in {folder_name} folder")
    
    # Clean up empty directories
    if not dry_run:
        cleanup_empty_directories(config)
    
    logger.info("File cleanup completed",
               total_files_cleaned=total_files,
               total_size_freed_mb=round(total_size / (1024 * 1024), 2),
               dry_run=dry_run)


def cleanup_empty_directories(config):
    """Remove empty directories."""
    logger.info("Cleaning up empty directories")
    
    folders_to_check = [
        config.UPLOAD_FOLDER,
        config.RESULTS_FOLDER,
        config.TEMP_FOLDER,
    ]
    
    if config.VIRUS_SCANNING_ENABLED:
        folders_to_check.append(config.QUARANTINE_FOLDER)
    
    for folder_path in folders_to_check:
        if not folder_path.exists():
            continue
            
        try:
            # Walk bottom-up to remove empty subdirectories first
            for dirpath, dirnames, filenames in os.walk(str(folder_path), topdown=False):
                dir_path = Path(dirpath)
                
                # Skip the root folder
                if dir_path == folder_path:
                    continue
                
                # Check if directory is empty
                try:
                    if not any(dir_path.iterdir()):
                        dir_path.rmdir()
                        logger.debug("Empty directory removed", path=str(dir_path))
                except OSError:
                    # Directory not empty or other error
                    pass
                    
        except Exception as e:
            logger.error("Error cleaning empty directories", folder=str(folder_path), error=str(e))


def get_storage_stats(config):
    """Get storage statistics for all folders."""
    logger.info("Gathering storage statistics")
    
    folders_to_check = [
        (config.UPLOAD_FOLDER, "uploads"),
        (config.RESULTS_FOLDER, "results"),
        (config.TEMP_FOLDER, "temp"),
    ]
    
    if config.VIRUS_SCANNING_ENABLED:
        folders_to_check.append((config.QUARANTINE_FOLDER, "quarantine"))
    
    total_files = 0
    total_size = 0
    
    for folder_path, folder_name in folders_to_check:
        if not folder_path.exists():
            logger.info(f"{folder_name.title()} folder does not exist", path=str(folder_path))
            continue
        
        folder_files = 0
        folder_size = 0
        oldest_file = None
        newest_file = None
        
        try:
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    file_stat = file_path.stat()
                    file_modified = datetime.fromtimestamp(file_stat.st_mtime)
                    
                    folder_files += 1
                    folder_size += file_stat.st_size
                    
                    if oldest_file is None or file_modified < oldest_file:
                        oldest_file = file_modified
                    if newest_file is None or file_modified > newest_file:
                        newest_file = file_modified
        
        except Exception as e:
            logger.error(f"Error getting stats for {folder_name}", error=str(e))
            continue
        
        total_files += folder_files
        total_size += folder_size
        
        logger.info(f"{folder_name.title()} folder statistics",
                   files=folder_files,
                   size_mb=round(folder_size / (1024 * 1024), 2),
                   oldest_file=oldest_file.isoformat() if oldest_file else None,
                   newest_file=newest_file.isoformat() if newest_file else None)
    
    logger.info("Total storage statistics",
               total_files=total_files,
               total_size_mb=round(total_size / (1024 * 1024), 2))


def force_cleanup_all(config, confirm: bool = False):
    """Force cleanup of all files."""
    if not confirm:
        logger.error("Force cleanup requires confirmation. Use --confirm flag.")
        return
    
    logger.warning("Starting FORCE cleanup - ALL FILES WILL BE DELETED")
    
    folders_to_clean = [
        (config.UPLOAD_FOLDER, "uploads"),
        (config.RESULTS_FOLDER, "results"),
        (config.TEMP_FOLDER, "temp"),
    ]
    
    if config.VIRUS_SCANNING_ENABLED:
        folders_to_clean.append((config.QUARANTINE_FOLDER, "quarantine"))
    
    total_files = 0
    total_size = 0
    
    for folder_path, folder_name in folders_to_clean:
        if not folder_path.exists():
            continue
        
        folder_files = 0
        folder_size = 0
        
        try:
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    file_size = file_path.stat().st_size
                    
                    try:
                        file_path.unlink()
                        folder_files += 1
                        folder_size += file_size
                    except Exception as e:
                        logger.error("Failed to delete file", file=str(file_path), error=str(e))
            
            # Remove empty directories
            for dirpath, dirnames, filenames in os.walk(str(folder_path), topdown=False):
                dir_path = Path(dirpath)
                if dir_path != folder_path:
                    try:
                        if not any(dir_path.iterdir()):
                            dir_path.rmdir()
                    except OSError:
                        pass
        
        except Exception as e:
            logger.error(f"Error during force cleanup of {folder_name}", error=str(e))
            continue
        
        total_files += folder_files
        total_size += folder_size
        
        logger.info(f"Force cleaned {folder_name} folder",
                   files_deleted=folder_files,
                   size_freed_mb=round(folder_size / (1024 * 1024), 2))
    
    logger.warning("Force cleanup completed",
                  total_files_deleted=total_files,
                  total_size_freed_mb=round(total_size / (1024 * 1024), 2))


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="File cleanup and maintenance for IFC Walls application"
    )
    
    parser.add_argument(
        'action',
        choices=['cleanup', 'stats', 'force-cleanup'],
        help='Action to perform'
    )
    
    parser.add_argument(
        '--max-age-days',
        type=int,
        default=7,
        help='Maximum age of files to keep (default: 7 days)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be cleaned without actually deleting files'
    )
    
    parser.add_argument(
        '--confirm',
        action='store_true',
        help='Confirm destructive operations (required for force-cleanup)'
    )
    
    parser.add_argument(
        '--env',
        default=None,
        help='Environment to use (development, testing, production)'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        import logging
        logging.basicConfig(level=logging.DEBUG)
        structlog.configure(
            wrapper_class=structlog.make_filtering_bound_logger(10),  # DEBUG level
        )
    
    # Set environment
    if args.env:
        os.environ['FLASK_ENV'] = args.env
    
    try:
        # Load configuration
        config = create_config()
        logger.info("Configuration loaded", env=os.getenv('FLASK_ENV', 'development'))
        
        # Perform requested action
        if args.action == 'cleanup':
            cleanup_old_files(config, args.max_age_days, args.dry_run)
        elif args.action == 'stats':
            get_storage_stats(config)
        elif args.action == 'force-cleanup':
            force_cleanup_all(config, args.confirm)
        
    except Exception as e:
        logger.error("Script failed", error=str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()