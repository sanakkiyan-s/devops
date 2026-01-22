# config.py - Configuration management via environment variables
import os


class Config:
    """Application configuration from environment variables."""
    
    # Application settings
    APP_NAME = os.getenv("APP_NAME", "resilient-webserver")
    APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    
    # Server settings
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "3000"))
    
    # Logging settings
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "json")  # json or text
    
    # Metrics settings
    METRICS_ENABLED = os.getenv("METRICS_ENABLED", "true").lower() == "true"
    
    # Health check settings
    HEALTH_CHECK_PATH = os.getenv("HEALTH_CHECK_PATH", "/health")
    READY_CHECK_PATH = os.getenv("READY_CHECK_PATH", "/ready")
    
    @classmethod
    def is_production(cls):
        return cls.ENVIRONMENT == "production"
