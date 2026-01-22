# app.py - Production-ready Flask application with metrics, logging, and graceful shutdown
import signal
import sys
import time
import logging
import json
from datetime import datetime
from functools import wraps

from flask import Flask, jsonify, request, g, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config


# =============================================================================
# Structured JSON Logging
# =============================================================================
class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""
    
    def format(self, record):
        log_record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "environment": Config.ENVIRONMENT,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, "request_id"):
            log_record["request_id"] = record.request_id
        if hasattr(record, "method"):
            log_record["method"] = record.method
        if hasattr(record, "path"):
            log_record["path"] = record.path
        if hasattr(record, "status_code"):
            log_record["status_code"] = record.status_code
        if hasattr(record, "duration_ms"):
            log_record["duration_ms"] = record.duration_ms
            
        return json.dumps(log_record)


def setup_logging():
    """Configure structured logging."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, Config.LOG_LEVEL.upper()))
    
    handler = logging.StreamHandler(sys.stdout)
    
    if Config.LOG_FORMAT == "json":
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        ))
    
    root_logger.addHandler(handler)
    return logging.getLogger(Config.APP_NAME)


logger = setup_logging()


# =============================================================================
# Prometheus Metrics
# =============================================================================
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

REQUEST_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Number of HTTP requests in progress",
    ["method", "endpoint"]
)

APP_INFO = Gauge(
    "app_info",
    "Application information",
    ["version", "environment"]
)
APP_INFO.labels(version=Config.APP_VERSION, environment=Config.ENVIRONMENT).set(1)


# =============================================================================
# Flask Application
# =============================================================================
app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Application state for graceful shutdown
app_state = {
    "ready": True,
    "shutting_down": False,
    "start_time": time.time()
}


# =============================================================================
# Middleware
# =============================================================================
@app.before_request
def before_request():
    """Record request start time and track in-progress requests."""
    g.start_time = time.time()
    g.request_id = request.headers.get("X-Request-ID", f"req-{int(time.time() * 1000)}")
    
    endpoint = request.endpoint or "unknown"
    REQUEST_IN_PROGRESS.labels(method=request.method, endpoint=endpoint).inc()


@app.after_request
def after_request(response):
    """Log request and record metrics."""
    duration = time.time() - g.start_time
    endpoint = request.endpoint or "unknown"
    
    # Record metrics
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=endpoint,
        status_code=response.status_code
    ).inc()
    
    REQUEST_LATENCY.labels(
        method=request.method,
        endpoint=endpoint
    ).observe(duration)
    
    REQUEST_IN_PROGRESS.labels(method=request.method, endpoint=endpoint).dec()
    
    # Add security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["X-Request-ID"] = g.request_id
    
    # Structured logging
    extra = {
        "request_id": g.request_id,
        "method": request.method,
        "path": request.path,
        "status_code": response.status_code,
        "duration_ms": round(duration * 1000, 2)
    }
    
    log_msg = f"{request.method} {request.path} {response.status_code}"
    if response.status_code >= 500:
        logger.error(log_msg, extra=extra)
    elif response.status_code >= 400:
        logger.warning(log_msg, extra=extra)
    else:
        logger.info(log_msg, extra=extra)
    
    return response


# =============================================================================
# Error Handlers
# =============================================================================
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "error": "Not Found",
        "message": "The requested resource was not found",
        "status_code": 404
    }), 404


@app.errorhandler(500)
def internal_error(error):
    logger.exception("Internal server error")
    return jsonify({
        "error": "Internal Server Error",
        "message": "An unexpected error occurred",
        "status_code": 500
    }), 500


# =============================================================================
# Routes
# =============================================================================
@app.route("/")
def home():
    """Main endpoint."""
    return jsonify({
        "message": "My name is Badri Narayanan and I am a DevOps engineer",
        "service": Config.APP_NAME,
        "version": Config.APP_VERSION,
        "environment": Config.ENVIRONMENT
    }), 200


@app.route("/health")
def health():
    """Liveness probe - is the application running?"""
    return jsonify({
        "status": "UP",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }), 200


@app.route("/ready")
def ready():
    """Readiness probe - is the application ready to receive traffic?"""
    if app_state["shutting_down"]:
        return jsonify({
            "status": "SHUTTING_DOWN",
            "ready": False
        }), 503
    
    if not app_state["ready"]:
        return jsonify({
            "status": "NOT_READY",
            "ready": False
        }), 503
    
    return jsonify({
        "status": "READY",
        "ready": True,
        "uptime_seconds": round(time.time() - app_state["start_time"], 2)
    }), 200


@app.route("/metrics")
def metrics():
    """Prometheus metrics endpoint."""
    if not Config.METRICS_ENABLED:
        return jsonify({"error": "Metrics disabled"}), 404
    
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


# =============================================================================
# Graceful Shutdown
# =============================================================================
def graceful_shutdown(signum, frame):
    """Handle graceful shutdown on SIGTERM/SIGINT."""
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    
    # Mark as shutting down - readiness probe will fail
    app_state["shutting_down"] = True
    app_state["ready"] = False
    
    # Give load balancer time to stop sending traffic
    logger.info("Waiting for in-flight requests to complete...")
    time.sleep(5)
    
    logger.info("Shutdown complete")
    sys.exit(0)


# Register signal handlers
signal.signal(signal.SIGTERM, graceful_shutdown)
signal.signal(signal.SIGINT, graceful_shutdown)


# =============================================================================
# Main Entry Point
# =============================================================================
if __name__ == "__main__":
    logger.info(f"Starting {Config.APP_NAME} v{Config.APP_VERSION} in {Config.ENVIRONMENT} mode")
    logger.info(f"Listening on {Config.HOST}:{Config.PORT}")
    
    app.run(
        host=Config.HOST,
        port=Config.PORT,
        debug=Config.DEBUG,
        threaded=True
    )
