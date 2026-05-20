"""Application configuration."""

import os
from datetime import timedelta


class Config:
    """Base configuration loaded from environment variables with safe dev defaults."""

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "dev-secret-key-change-me-please-use-32bytes-min",
    )
    # When unset, `create_app` sets a SQLite file under the Flask instance folder.
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.environ.get(
        "JWT_SECRET_KEY",
        "dev-jwt-secret-change-me-please-use-32bytes-min",
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.environ.get("JWT_ACCESS_HOURS", "1"))
    )
    # Support: comma-separated emails promoted on startup (after create_all).
    SUPPORT_ADMIN_EMAILS = os.environ.get("SUPPORT_ADMIN_EMAILS", "")
    SUPPORT_AGENT_EMAILS = os.environ.get("SUPPORT_AGENT_EMAILS", "")
    # Rate limits (Flask-Limiter string format).
    SUPPORT_RATELIMIT_TICKETS = os.environ.get("SUPPORT_RATELIMIT_TICKETS", "20/minute")
    SUPPORT_RATELIMIT_MESSAGES = os.environ.get("SUPPORT_RATELIMIT_MESSAGES", "60/minute")
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = os.environ.get("RATELIMIT_ENABLED", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    # Caching (Flask-Caching). Use Redis in production via CACHE_TYPE=RedisCache + REDIS_URL.
    CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache")
    CACHE_REDIS_URL = os.environ.get("REDIS_URL") or os.environ.get("CACHE_REDIS_URL")
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get("CACHE_DEFAULT_TIMEOUT", "300"))
    # Celery
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get(
        "CELERY_RESULT_BACKEND",
        "redis://localhost:6379/1",
    )
    CELERY_TASK_ALWAYS_EAGER = (
        os.environ.get("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"
    )
    CELERY_TASK_EAGER_PROPAGATES = (
        os.environ.get("CELERY_TASK_EAGER_PROPAGATES", "false").lower() == "true"
    )


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///:memory:")
    CACHE_TYPE = "SimpleCache"
    CACHE_REDIS_URL = None
    CELERY_BROKER_URL = "memory://"
    CELERY_RESULT_BACKEND = "cache+memory://"
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True
    RATELIMIT_ENABLED = False


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
