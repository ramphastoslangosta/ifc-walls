# Secure File Handling System

The IFC Walls application includes a comprehensive secure file handling system that provides automatic cleanup, validation, and lifecycle management for all uploaded and processed files.

## Overview

The secure file handling system consists of several components:

1. **File Validator** - Validates uploaded files for security and integrity
2. **Secure File Handler** - Manages uploaded files with automatic cleanup
3. **Secure Temp File Manager** - Handles temporary files during processing
4. **Flask Integration** - Seamlessly integrates with the Flask application

## Components

### File Validator (`src/security/file_validator.py`)

Validates uploaded files to ensure they are safe and meet application requirements:

- **File Extension Validation** - Checks allowed file extensions
- **File Size Validation** - Enforces size limits
- **MIME Type Validation** - Validates file content type
- **File Signature Validation** - Checks file headers/magic numbers
- **IFC File Structure Validation** - Validates IFC file format
- **Virus Scanning** - Optional ClamAV integration
- **File Quarantine** - Isolates suspicious files

### Secure File Handler (`src/security/secure_file_handler.py`)

Manages uploaded and result files with automatic cleanup:

- **Secure File Storage** - Saves files with restrictive permissions
- **File Tracking** - Tracks all files with metadata
- **Automatic Cleanup** - Removes old files based on retention policies
- **Access Tracking** - Monitors file access patterns
- **Cleanup Protection** - Allows files to be protected from cleanup
- **Storage Statistics** - Provides storage usage information

### Secure Temp File Manager (`src/security/temp_file_manager.py`)

Handles temporary files during processing operations:

- **Secure Temp Files** - Creates temporary files with proper permissions
- **Automatic Cleanup** - Removes temp files when no longer needed
- **Context Managers** - Provides safe temp file usage patterns
- **Temp Directories** - Supports temporary directory creation
- **Exit Cleanup** - Ensures cleanup on application exit

### Flask Integration (`src/security/flask_integration.py`)

Integrates security components with Flask application:

- **Flask Extension** - Easy integration with Flask apps
- **Request Lifecycle** - Manages files during HTTP requests
- **Helper Functions** - Convenient functions for common operations
- **Error Handling** - Proper error handling and logging

## Configuration

The secure file handling system is configured through the application configuration:

```python
# File storage paths
UPLOAD_FOLDER = Path('/app/uploads')
RESULTS_FOLDER = Path('/app/results')
TEMP_FOLDER = Path('/app/temp')
QUARANTINE_FOLDER = Path('/app/quarantine')

# File cleanup and retention
FILE_RETENTION_DAYS = 7  # Keep files for 7 days
FILE_CLEANUP_INTERVAL = 3600  # Cleanup every hour (seconds)
TEMP_FILE_RETENTION_HOURS = 24  # Keep temp files for 24 hours

# File size limits
MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB

# Security features
VIRUS_SCANNING_ENABLED = True  # Enable virus scanning
```

## Usage

### Basic Flask Integration

```python
from flask import Flask
from security import SecureFileHandlingExtension

app = Flask(__name__)
app.config.from_object('config.ProductionConfig')

# Initialize secure file handling
secure_files = SecureFileHandlingExtension(app)
```

### File Upload Handling

```python
from flask import request
from security import validate_and_save_upload

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return 'No file provided', 400
    
    file = request.files['file']
    
    try:
        # Validate and save the uploaded file
        file_info = validate_and_save_upload(file)
        
        return {
            'file_id': file_info['file_id'],
            'filename': file_info['original_name'],
            'size': file_info['size']
        }
    except ValueError as e:
        return f'Validation error: {str(e)}', 400
    except Exception as e:
        return f'Upload failed: {str(e)}', 500
```

### Creating Result Files

```python
from security import create_secure_result_file

def process_file(file_id):
    # Process the file and generate results
    result_path = generate_csv_report(file_id)
    
    # Save result file with tracking
    result_info = create_secure_result_file(
        result_path, 
        'csv', 
        file_id
    )
    
    return result_info
```

### Working with Temporary Files

```python
from security import get_temp_manager

def process_with_temp_files():
    temp_manager = get_temp_manager()
    
    # Use context manager for automatic cleanup
    with temp_manager.temp_file(suffix='.ifc') as temp_file:
        # Work with temporary file
        temp_file.write(b'temporary data')
        
        # Process the file
        process_ifc_file(temp_file.path)
    
    # Temp file is automatically cleaned up
```

### Protecting Files from Cleanup

```python
from security import protect_file_from_cleanup, enable_file_cleanup

# Protect important file from cleanup
protect_file_from_cleanup(file_id)

# Later, re-enable cleanup
enable_file_cleanup(file_id)
```

## File Lifecycle

### Upload Lifecycle

1. **File Upload** - User uploads file via web interface
2. **Temporary Storage** - File saved to secure temporary location
3. **Validation** - File validated for security and format
4. **Secure Storage** - Valid file moved to secure upload folder
5. **Tracking** - File registered in tracking system
6. **Processing** - File processed by application
7. **Result Generation** - Results saved as tracked files
8. **Cleanup** - Files cleaned up based on retention policy

### Cleanup Process

The cleanup process runs automatically based on configuration:

1. **Scheduled Cleanup** - Runs at configured intervals
2. **Age Check** - Identifies files older than retention period
3. **Protection Check** - Skips protected files
4. **File Removal** - Deletes eligible files
5. **Registry Update** - Updates file tracking registry
6. **Statistics** - Logs cleanup statistics

## Security Features

### File Permissions

- **Restrictive Permissions** - Files created with 600 (owner read/write only)
- **Directory Permissions** - Directories created with 700 (owner access only)
- **Secure Locations** - Files stored outside web root

### Validation

- **Extension Whitelist** - Only allowed file extensions accepted
- **Size Limits** - Files must be within configured size limits
- **Content Validation** - File content validated against declared type
- **IFC Validation** - IFC files validated for proper structure

### Isolation

- **Quarantine** - Suspicious files isolated in quarantine folder
- **Temporary Isolation** - Files validated in temporary location first
- **Process Isolation** - Each request uses separate temporary space

## Monitoring and Statistics

### Storage Statistics

```python
from security import get_storage_statistics

stats = get_storage_statistics()
print(f"Upload files: {stats['file_storage']['upload_folder']['files']}")
print(f"Storage used: {stats['file_storage']['upload_folder']['total_size_mb']} MB")
```

### File Access Tracking

```python
from security import mark_file_accessed

# Mark file as accessed to delay cleanup
mark_file_accessed(file_id)
```

## Command Line Tools

### Cleanup Script

The `scripts/cleanup_files.py` script provides manual file maintenance:

```bash
# Check storage statistics
./scripts/cleanup_files.py stats

# Clean up files older than 3 days (dry run)
./scripts/cleanup_files.py cleanup --max-age-days 3 --dry-run

# Actual cleanup
./scripts/cleanup_files.py cleanup --max-age-days 7

# Force cleanup all files (requires confirmation)
./scripts/cleanup_files.py force-cleanup --confirm
```

## Best Practices

### File Handling

1. **Always use context managers** for temporary files
2. **Validate files before processing** using the validation system
3. **Track result files** to ensure proper cleanup
4. **Protect important files** from automatic cleanup when needed

### Security

1. **Never trust user input** - always validate uploaded files
2. **Use secure temp storage** for file processing
3. **Monitor file access patterns** for security insights
4. **Regularly review quarantined files**

### Performance

1. **Configure appropriate retention periods** to balance storage and cleanup
2. **Monitor storage usage** to prevent disk space issues
3. **Use cleanup scripts** for maintenance during low-usage periods
4. **Consider file compression** for long-term storage

## Troubleshooting

### Common Issues

1. **Permission Errors**
   - Ensure application has write access to storage directories
   - Check file system permissions

2. **Storage Full**
   - Run cleanup scripts to free space
   - Adjust retention policies if needed

3. **Validation Failures**
   - Check file format and size requirements
   - Review validation logs for specific errors

4. **Cleanup Not Running**
   - Verify cleanup interval configuration
   - Check application logs for cleanup errors

### Logging

The system provides detailed logging at various levels:

- **INFO** - General operations and statistics
- **WARNING** - Non-critical issues and validation failures
- **ERROR** - Critical errors requiring attention
- **DEBUG** - Detailed operation information

Monitor logs regularly to ensure proper system operation.

## Development and Testing

### Running Tests

```bash
# Run security-related tests
pytest tests/unit/test_security/ -v

# Run integration tests
pytest tests/integration/test_file_handling.py -v
```

### Local Development

For development, use relaxed settings:

```python
# Development configuration
FILE_RETENTION_DAYS = 1  # Short retention for testing
FILE_CLEANUP_INTERVAL = 60  # Frequent cleanup
VIRUS_SCANNING_ENABLED = False  # Disable for development
```

This comprehensive secure file handling system ensures that your IFC Walls application handles files safely, efficiently, and with proper lifecycle management.