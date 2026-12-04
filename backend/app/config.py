import os


def _bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-solo-local-no-usar-en-prod")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///canchas-dev.db")
    MIGRATION_DATABASE_URL = os.environ.get("MIGRATION_DATABASE_URL")
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    AWS_REGION = os.environ.get("AWS_REGION", "us-east-2")
    DYNAMODB_TABLE = os.environ.get("DYNAMODB_TABLE", "BitacoraReservas")
    BITACORA_BACKEND = os.environ.get("BITACORA_BACKEND", "memory")

    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]

    SESSION_COOKIE_NAME = "canchas_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 horas

    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "120 per minute")
    RATELIMIT_LOGIN = os.environ.get("RATELIMIT_LOGIN", "10 per minute")
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    # Reglas de negocio de reservas
    RESERVA_MIN_MINUTOS = 30
    RESERVA_MAX_MINUTOS = 240
    RESERVA_MAX_DIAS_ADELANTE = 90

    MAX_CONTENT_LENGTH = 16 * 1024


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    BITACORA_BACKEND = "memory"
    RATELIMIT_ENABLED = True
    RATELIMIT_DEFAULT = "1000 per minute"
    RATELIMIT_LOGIN = "1000 per minute"
