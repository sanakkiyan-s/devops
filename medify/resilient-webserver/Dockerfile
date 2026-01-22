# =============================================================================
# BUILDER STAGE
# =============================================================================
FROM python:3.11-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY src/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# =============================================================================
# RUNTIME STAGE
# =============================================================================
FROM python:3.11-slim

# OCI Labels for container metadata
LABEL org.opencontainers.image.title="resilient-webserver" \
      org.opencontainers.image.description="Production-ready Flask webserver with metrics and health checks" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.vendor="DevOps Team" \
      org.opencontainers.image.authors="Badri Narayanan" \
      org.opencontainers.image.source="https://github.com/example/resilient-webserver"

# Security: Create non-root user
RUN groupadd -r appgroup && useradd -r -g appgroup -d /app -s /sbin/nologin appuser

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application code
COPY src/ .

# Set ownership to non-root user
RUN chown -R appuser:appgroup /app

# Switch to non-root user
USER appuser

# Environment variables with defaults
ENV APP_NAME="resilient-webserver" \
    APP_VERSION="1.0.0" \
    ENVIRONMENT="production" \
    HOST="0.0.0.0" \
    PORT="3000" \
    LOG_LEVEL="INFO" \
    LOG_FORMAT="json" \
    METRICS_ENABLED="true" \
    PYTHONUNBUFFERED="1" \
    PYTHONDONTWRITEBYTECODE="1"

EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:3000/health')" || exit 1

# Run with gunicorn for production
CMD ["gunicorn", "--bind", "0.0.0.0:3000", "--workers", "2", "--threads", "4", \
     "--access-logfile", "-", "--error-logfile", "-", \
     "--timeout", "30", "--graceful-timeout", "10", \
     "app:app"]