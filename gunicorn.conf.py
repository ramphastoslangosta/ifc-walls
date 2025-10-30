"""
Gunicorn configuration for IFC Walls application.
"""

import os
import multiprocessing
from pathlib import Path

# Server socket
bind = os.getenv('GUNICORN_BIND', '0.0.0.0:8000')
backlog = int(os.getenv('GUNICORN_BACKLOG', '2048'))

# Worker processes
workers = int(os.getenv('GUNICORN_WORKERS', multiprocessing.cpu_count() * 2 + 1))
worker_class = os.getenv('GUNICORN_WORKER_CLASS', 'sync')
worker_connections = int(os.getenv('GUNICORN_WORKER_CONNECTIONS', '1000'))
max_requests = int(os.getenv('GUNICORN_MAX_REQUESTS', '1000'))
max_requests_jitter = int(os.getenv('GUNICORN_MAX_REQUESTS_JITTER', '100'))
timeout = int(os.getenv('GUNICORN_TIMEOUT', '300'))  # 5 minutes for large file processing
keepalive = int(os.getenv('GUNICORN_KEEPALIVE', '5'))

# Process naming
proc_name = 'ifc-walls'

# Logging
accesslog = os.getenv('GUNICORN_ACCESS_LOG', '-')  # stdout
errorlog = os.getenv('GUNICORN_ERROR_LOG', '-')   # stderr
loglevel = os.getenv('GUNICORN_LOG_LEVEL', 'info')
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Security
limit_request_line = int(os.getenv('GUNICORN_LIMIT_REQUEST_LINE', '4096'))
limit_request_fields = int(os.getenv('GUNICORN_LIMIT_REQUEST_FIELDS', '100'))
limit_request_field_size = int(os.getenv('GUNICORN_LIMIT_REQUEST_FIELD_SIZE', '8190'))

# Process management
preload_app = os.getenv('GUNICORN_PRELOAD_APP', 'True').lower() == 'true'
daemon = False  # Don't daemonize in container environments
pidfile = os.getenv('GUNICORN_PID_FILE', '/tmp/gunicorn.pid')
user = os.getenv('GUNICORN_USER', None)
group = os.getenv('GUNICORN_GROUP', None)
tmp_upload_dir = os.getenv('GUNICORN_TMP_UPLOAD_DIR', '/tmp')

# SSL Configuration (if using HTTPS termination at Gunicorn level)
keyfile = os.getenv('GUNICORN_KEYFILE', None)
certfile = os.getenv('GUNICORN_CERTFILE', None)
ssl_version = os.getenv('GUNICORN_SSL_VERSION', None)
cert_reqs = os.getenv('GUNICORN_CERT_REQS', None)
ca_certs = os.getenv('GUNICORN_CA_CERTS', None)
suppress_ragged_eofs = True

# Worker tuning for file upload handling
worker_tmp_dir = '/dev/shm'  # Use RAM for temporary worker files


def on_starting(server):
    """Called just before the master process is initialized."""
    server.log.info("Starting IFC Walls application...")


def when_ready(server):
    """Called just after the server is started."""
    server.log.info(f"IFC Walls server is ready. Listening on: {bind}")


def worker_int(worker):
    """Called just after a worker has been gracefully killed."""
    worker.log.info(f"Worker {worker.pid} received INT signal")


def pre_fork(server, worker):
    """Called just before a worker is forked."""
    server.log.debug(f"Worker {worker.pid} about to be forked")


def post_fork(server, worker):
    """Called just after a worker has been forked."""
    server.log.info(f"Worker spawned (pid: {worker.pid})")


def worker_abort(worker):
    """Called when a worker receives the SIGABRT signal."""
    worker.log.warning(f"Worker {worker.pid} received SIGABRT signal")


def on_exit(server):
    """Called just before exiting."""
    server.log.info("IFC Walls application shutting down...")


def on_reload(server):
    """Called to recycle workers during a reload via SIGHUP."""
    server.log.info("Reloading IFC Walls application...")


# Custom configuration validation
def validate_config():
    """Validate Gunicorn configuration."""
    errors = []
    
    # Validate worker count
    if workers < 1:
        errors.append("Workers must be >= 1")
    elif workers > 32:
        errors.append("Workers should not exceed 32 for this application")
    
    # Validate timeout for file processing
    if timeout < 60:
        errors.append("Timeout should be at least 60 seconds for file processing")
    
    # Validate memory limits
    try:
        import psutil
        available_memory = psutil.virtual_memory().available
        estimated_memory_per_worker = 256 * 1024 * 1024  # 256MB per worker
        if workers * estimated_memory_per_worker > available_memory * 0.8:
            errors.append("Too many workers for available memory")
    except ImportError:
        pass  # psutil not available
    
    return errors


# Run validation on import
validation_errors = validate_config()
if validation_errors:
    for error in validation_errors:
        print(f"Gunicorn Config Error: {error}")


# Environment-specific overrides
if os.getenv('FLASK_ENV') == 'development':
    # Development overrides
    workers = 1
    reload = True
    timeout = 0  # No timeout in development
    loglevel = 'debug'
elif os.getenv('FLASK_ENV') == 'testing':
    # Testing overrides
    workers = 1
    timeout = 30
    loglevel = 'error'