"""
Comprehensive file security validation for IFC Walls application.

This module provides multiple layers of security for file uploads including:
- File type validation
- Content verification
- Virus scanning
- Size limits
- Quarantine management
"""

import os
import hashlib
import magic
import tempfile
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import structlog

try:
    import pyclamd
    CLAMAV_AVAILABLE = True
except ImportError:
    CLAMAV_AVAILABLE = False

logger = structlog.get_logger()


class FileValidationError(Exception):
    """Exception raised when file validation fails."""
    pass


class QuarantineEntry:
    """Represents a quarantined file."""
    
    def __init__(self, file_path: Path, reason: str, threat_type: str = "unknown"):
        self.file_path = file_path
        self.reason = reason
        self.threat_type = threat_type
        self.timestamp = datetime.now()
        self.original_name = None
        self.file_hash = None
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging."""
        return {
            'file_path': str(self.file_path),
            'reason': self.reason,
            'threat_type': self.threat_type,
            'timestamp': self.timestamp.isoformat(),
            'original_name': self.original_name,
            'file_hash': self.file_hash
        }


class IFCFileValidator:
    """Comprehensive IFC file security validator."""
    
    # Known IFC MIME types
    IFC_MIME_TYPES = {
        'application/step',
        'application/x-step',
        'text/plain',  # Some IFC files are detected as plain text
        'application/octet-stream'  # Generic binary
    }
    
    # IFC file signatures (magic bytes)
    IFC_SIGNATURES = [
        b'ISO-10303-21;',  # Standard IFC header
    ]
    
    # Maximum allowed file sizes (in bytes)
    MAX_FILE_SIZES = {
        'small': 10 * 1024 * 1024,   # 10MB
        'medium': 50 * 1024 * 1024,  # 50MB  
        'large': 100 * 1024 * 1024,  # 100MB
        'xlarge': 500 * 1024 * 1024  # 500MB (with special authorization)
    }
    
    # Suspicious patterns in IFC files
    SUSPICIOUS_PATTERNS = [
        b'<script',
        b'javascript:',
        b'vbscript:',
        b'data:text/html',
        b'<?php',
        b'#!/bin/bash',
        b'#!/bin/sh',
        b'powershell',
        b'cmd.exe',
    ]
    
    def __init__(self, config):
        """Initialize file validator with configuration."""
        self.config = config
        self.quarantine_folder = Path(config.QUARANTINE_FOLDER)
        self.quarantine_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize magic for file type detection
        try:
            self.magic_mime = magic.Magic(mime=True)
            self.magic_desc = magic.Magic()
        except Exception as e:
            logger.error("Failed to initialize python-magic", error=str(e))
            self.magic_mime = None
            self.magic_desc = None
        
        # Initialize ClamAV if available and enabled
        self.clamav = None
        if CLAMAV_AVAILABLE and config.VIRUS_SCANNING_ENABLED:
            try:
                self.clamav = pyclamd.ClamdUnixSocket()
                # Test connection
                if not self.clamav.ping():
                    logger.warning("ClamAV daemon not responding, virus scanning disabled")
                    self.clamav = None
                else:
                    logger.info("ClamAV virus scanning enabled")
            except Exception as e:
                logger.warning("Failed to initialize ClamAV", error=str(e))
                self.clamav = None
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file."""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(chunk)
            return sha256_hash.hexdigest()
        except Exception as e:
            logger.error("Failed to calculate file hash", file=str(file_path), error=str(e))
            return None
    
    def validate_file_extension(self, filename: str) -> bool:
        """Validate file extension."""
        file_ext = Path(filename).suffix.lower()
        return file_ext in self.config.ALLOWED_EXTENSIONS
    
    def validate_file_size(self, file_path: Path, size_limit: str = 'large') -> bool:
        """Validate file size against limits."""
        try:
            file_size = file_path.stat().st_size
            max_size = self.MAX_FILE_SIZES.get(size_limit, self.MAX_FILE_SIZES['large'])
            
            if file_size > max_size:
                logger.warning("File exceeds size limit", 
                             file_size=file_size, 
                             max_size=max_size, 
                             limit_type=size_limit)
                return False
            return True
        except Exception as e:
            logger.error("Failed to check file size", file=str(file_path), error=str(e))
            return False
    
    def validate_mime_type(self, file_path: Path) -> bool:
        """Validate file MIME type."""
        if not self.magic_mime:
            logger.warning("python-magic not available, skipping MIME type validation")
            return True
        
        try:
            mime_type = self.magic_mime.from_file(str(file_path))
            
            # Check against known IFC MIME types
            if mime_type in self.IFC_MIME_TYPES:
                return True
            
            logger.warning("Unexpected MIME type", 
                         file=str(file_path), 
                         mime_type=mime_type, 
                         expected=list(self.IFC_MIME_TYPES))
            return False
            
        except Exception as e:
            logger.error("Failed to determine MIME type", file=str(file_path), error=str(e))
            return False
    
    def validate_file_signature(self, file_path: Path) -> bool:
        """Validate file signature (magic bytes)."""
        try:
            with open(file_path, 'rb') as f:
                header = f.read(1024)  # Read first 1KB
                
            # Check for IFC signatures
            for signature in self.IFC_SIGNATURES:
                if header.startswith(signature):
                    return True
            
            logger.warning("No valid IFC signature found", file=str(file_path))
            return False
            
        except Exception as e:
            logger.error("Failed to read file signature", file=str(file_path), error=str(e))
            return False
    
    def scan_for_suspicious_content(self, file_path: Path) -> List[str]:
        """Scan file for suspicious patterns."""
        suspicious_findings = []
        
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
                
            for pattern in self.SUSPICIOUS_PATTERNS:
                if pattern in content:
                    suspicious_findings.append(f"Suspicious pattern found: {pattern.decode('utf-8', errors='ignore')}")
                    
        except Exception as e:
            logger.error("Failed to scan file content", file=str(file_path), error=str(e))
            suspicious_findings.append(f"Content scan failed: {e}")
        
        return suspicious_findings
    
    def validate_ifc_structure(self, file_path: Path) -> Tuple[bool, List[str]]:
        """Validate basic IFC file structure."""
        issues = []
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(10000)  # Read first 10KB
                
            # Check for required IFC sections
            if 'HEADER;' not in content:
                issues.append("Missing HEADER section")
            
            if 'FILE_DESCRIPTION' not in content:
                issues.append("Missing FILE_DESCRIPTION")
                
            if 'FILE_NAME' not in content:
                issues.append("Missing FILE_NAME")
                
            if 'FILE_SCHEMA' not in content:
                issues.append("Missing FILE_SCHEMA")
                
            if 'ENDSEC;' not in content:
                issues.append("Missing ENDSEC marker")
                
            if 'DATA;' not in content:
                issues.append("Missing DATA section")
            
            # Check for suspicious scripts or embedded content
            suspicious_content = self.scan_for_suspicious_content(file_path)
            issues.extend(suspicious_content)
            
            return len(issues) == 0, issues
            
        except Exception as e:
            issues.append(f"Failed to validate IFC structure: {e}")
            return False, issues
    
    def virus_scan(self, file_path: Path) -> Tuple[bool, Optional[str]]:
        """Scan file for viruses using ClamAV."""
        if not self.clamav:
            return True, None  # No virus scanner available
        
        try:
            result = self.clamav.scan_file(str(file_path))
            
            if result is None:
                return True, None  # Clean file
            else:
                # Virus found
                virus_name = result.get(str(file_path), 'Unknown virus')
                logger.warning("Virus detected", file=str(file_path), virus=virus_name)
                return False, virus_name
                
        except Exception as e:
            logger.error("Virus scan failed", file=str(file_path), error=str(e))
            return False, f"Scan failed: {e}"
    
    def quarantine_file(self, file_path: Path, reason: str, threat_type: str = "unknown") -> QuarantineEntry:
        """Move file to quarantine folder."""
        try:
            # Create quarantine entry
            entry = QuarantineEntry(file_path, reason, threat_type)
            entry.original_name = file_path.name
            entry.file_hash = self.calculate_file_hash(file_path)
            
            # Generate quarantine filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            quarantine_name = f"{timestamp}_{entry.file_hash[:16]}_{file_path.name}"
            quarantine_path = self.quarantine_folder / quarantine_name
            
            # Move file to quarantine
            shutil.move(str(file_path), str(quarantine_path))
            entry.file_path = quarantine_path
            
            # Log quarantine action
            logger.warning("File quarantined", **entry.to_dict())
            
            # Write quarantine metadata
            metadata_path = quarantine_path.with_suffix('.metadata')
            with open(metadata_path, 'w') as f:
                import json
                json.dump(entry.to_dict(), f, indent=2)
            
            return entry
            
        except Exception as e:
            logger.error("Failed to quarantine file", file=str(file_path), error=str(e))
            raise FileValidationError(f"Quarantine failed: {e}")
    
    def validate_file(self, file_path: Path, filename: str = None, size_limit: str = 'large') -> Dict[str, Any]:
        """
        Comprehensive file validation.
        
        Returns:
            Dictionary with validation results:
            - valid: bool - Overall validation result
            - issues: List[str] - List of issues found
            - threat_level: str - Assessment of threat level
            - quarantine_entry: QuarantineEntry - If file was quarantined
        """
        if filename is None:
            filename = file_path.name
            
        validation_result = {
            'valid': True,
            'issues': [],
            'threat_level': 'none',
            'quarantine_entry': None,
            'file_hash': None,
            'checks_performed': []
        }
        
        logger.info("Starting file validation", file=filename, path=str(file_path))
        
        try:
            # Calculate file hash for tracking
            validation_result['file_hash'] = self.calculate_file_hash(file_path)
            
            # 1. File extension validation
            validation_result['checks_performed'].append('extension')
            if not self.validate_file_extension(filename):
                validation_result['issues'].append(f"Invalid file extension: {Path(filename).suffix}")
                validation_result['valid'] = False
                validation_result['threat_level'] = 'medium'
            
            # 2. File size validation
            validation_result['checks_performed'].append('size')
            if not self.validate_file_size(file_path, size_limit):
                validation_result['issues'].append(f"File exceeds size limit ({size_limit})")
                validation_result['valid'] = False
                validation_result['threat_level'] = 'low'
            
            # 3. MIME type validation
            validation_result['checks_performed'].append('mime_type')
            if not self.validate_mime_type(file_path):
                validation_result['issues'].append("Invalid MIME type for IFC file")
                validation_result['valid'] = False
                validation_result['threat_level'] = 'medium'
            
            # 4. File signature validation
            validation_result['checks_performed'].append('signature')
            if not self.validate_file_signature(file_path):
                validation_result['issues'].append("Invalid IFC file signature")
                validation_result['valid'] = False
                validation_result['threat_level'] = 'medium'
            
            # 5. IFC structure validation
            validation_result['checks_performed'].append('ifc_structure')
            structure_valid, structure_issues = self.validate_ifc_structure(file_path)
            if not structure_valid:
                validation_result['issues'].extend(structure_issues)
                validation_result['valid'] = False
                # Suspicious content raises threat level to high
                if any('Suspicious pattern' in issue for issue in structure_issues):
                    validation_result['threat_level'] = 'high'
                else:
                    validation_result['threat_level'] = 'medium'
            
            # 6. Virus scanning
            validation_result['checks_performed'].append('virus_scan')
            virus_clean, virus_info = self.virus_scan(file_path)
            if not virus_clean:
                validation_result['issues'].append(f"Virus detected: {virus_info}")
                validation_result['valid'] = False
                validation_result['threat_level'] = 'critical'
            
            # Determine final actions
            if not validation_result['valid']:
                threat_level = validation_result['threat_level']
                
                # Quarantine files with medium or higher threat level
                if threat_level in ['medium', 'high', 'critical']:
                    reason = f"Security validation failed: {', '.join(validation_result['issues'])}"
                    validation_result['quarantine_entry'] = self.quarantine_file(
                        file_path, reason, threat_level
                    )
                
                logger.warning("File validation failed", 
                             file=filename,
                             issues=validation_result['issues'],
                             threat_level=threat_level)
            else:
                logger.info("File validation passed", file=filename)
            
        except Exception as e:
            logger.error("File validation error", file=filename, error=str(e))
            validation_result['valid'] = False
            validation_result['issues'].append(f"Validation error: {e}")
            validation_result['threat_level'] = 'high'
            
            # Quarantine files that can't be validated
            try:
                validation_result['quarantine_entry'] = self.quarantine_file(
                    file_path, f"Validation failed: {e}", 'high'
                )
            except Exception:
                pass  # Already logged in quarantine_file
        
        return validation_result
    
    def cleanup_quarantine(self, max_age_days: int = 30) -> int:
        """Clean up old quarantine files."""
        if not self.quarantine_folder.exists():
            return 0
            
        cleanup_count = 0
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        
        try:
            for file_path in self.quarantine_folder.iterdir():
                if file_path.is_file() and not file_path.name.endswith('.metadata'):
                    # Check file modification time
                    file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                    
                    if file_mtime < cutoff_date:
                        # Remove file and its metadata
                        metadata_path = file_path.with_suffix('.metadata')
                        
                        file_path.unlink()
                        if metadata_path.exists():
                            metadata_path.unlink()
                        
                        cleanup_count += 1
                        logger.info("Removed old quarantine file", 
                                  file=file_path.name, 
                                  age_days=(datetime.now() - file_mtime).days)
        
        except Exception as e:
            logger.error("Error cleaning up quarantine", error=str(e))
        
        if cleanup_count > 0:
            logger.info("Quarantine cleanup completed", files_removed=cleanup_count)
        
        return cleanup_count


def create_file_validator(config) -> IFCFileValidator:
    """Create and return a configured file validator."""
    return IFCFileValidator(config)