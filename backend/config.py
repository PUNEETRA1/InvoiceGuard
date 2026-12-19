"""Application configuration for InvoiceGuard backend."""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> list[str]:
    if not value:
        return [
            "http://127.0.0.1:5500",
            "http://localhost:5500",
            "http://127.0.0.1:8080",
            "http://localhost:8080",
            "http://127.0.0.1:3000",
            "http://localhost:3000",
        ]
    return [origin.strip() for origin in value.split(",") if origin.strip()]


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-invoiceguard-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-invoiceguard-jwt-secret-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.environ.get("JWT_ACCESS_TOKEN_MINUTES", "120"))
    )

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'invoiceguard.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}}

    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "5")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

    CORS_ORIGINS = _parse_origins(os.environ.get("CORS_ORIGINS"))

    AMOUNT_TOLERANCE = os.environ.get("AMOUNT_TOLERANCE", "0.05")
    ALLOW_FINANCE_SUPPLIER_CREATE = _parse_bool(
        os.environ.get("ALLOW_FINANCE_SUPPLIER_CREATE"), default=True
    )

    LOGIN_RATE_LIMIT_MAX = int(os.environ.get("LOGIN_RATE_LIMIT_MAX", "10"))
    LOGIN_RATE_LIMIT_WINDOW = int(os.environ.get("LOGIN_RATE_LIMIT_WINDOW", "300"))

    TESTING = False
    DEBUG = _parse_bool(os.environ.get("FLASK_DEBUG"), default=False)


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True


class ProductionConfig(Config):
    """Production / Docker configuration."""

    DEBUG = False


class TestingConfig(Config):
    """Isolated test configuration using a temporary database."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-invoiceguard-secret-key-at-least-32-bytes"
    JWT_SECRET_KEY = "test-invoiceguard-jwt-secret-key-at-least-32-bytes"
    LOGIN_RATE_LIMIT_MAX = 100
    ALLOW_FINANCE_SUPPLIER_CREATE = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
