"""
OLIGOBOT WebApp - Configuration
Environment-based configuration management
"""

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


_WEBAPP_DIR = Path(__file__).resolve().parent.parent
_ROOT_DIR = _WEBAPP_DIR.parent
_DEFAULT_PUBLIC_DIR = str(_WEBAPP_DIR / "public")
_DEFAULT_SRC_DIR = str(_WEBAPP_DIR / "src")


def _load_eadl_roles() -> tuple[List[int], List[int]]:
    eadl_cfg = _ROOT_DIR / "eadl_config.json"
    admins: List[int] = []
    experts: List[int] = []
    if eadl_cfg.exists():
        try:
            data = json.loads(eadl_cfg.read_text(encoding="utf-8"))
            admins = [int(x) for x in data.get("admins", []) if str(x).isdigit()]
            experts = [int(x) for x in data.get("experts", []) if str(x).isdigit()]
        except Exception:
            pass
    env_admin = os.getenv("ADMIN_ID", "")
    if env_admin.isdigit():
        admins.append(int(env_admin))
    return list(set(admins)), list(set(experts))


_DEFAULT_ADMINS, _DEFAULT_EXPERTS = _load_eadl_roles()


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Environment
    ENVIRONMENT: str = Field(default="production", description="Environment: development, staging, production")
    DEBUG: bool = Field(default=False, description="Debug mode")

    # Security
    JWT_SECRET_KEY: str = Field(default="", description="JWT secret key (REQUIRED in production)")
    # Dev-only escape hatch for the /auth/dev-login endpoint. Never enable in production.
    WEBAPP_DEV_LOGIN: bool = Field(default=False, description="Enable /auth/dev-login for local development only")
    TELEGRAM_BOT_TOKEN: str = Field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN", ""), description="Telegram bot token for initData validation")

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=[
            "https://oligobot.ir",
            "https://www.oligobot.ir",
            "https://web.telegram.org",
            "http://localhost:3000",
            "http://localhost:8000",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8000"
        ],
        description="Allowed CORS origins"
    )

    # Database
    DATABASE_URL: str = Field(default="postgresql+asyncpg://user:pass@localhost/oligobot", description="PostgreSQL connection URL")
    DATABASE_POOL_SIZE: int = Field(default=10, description="Database connection pool size")
    DATABASE_MAX_OVERFLOW: int = Field(default=20, description="Database max overflow")

    # Redis
    REDIS_URL: str = Field(default="redis://localhost:6379/0", description="Redis connection URL")
    REDIS_MAX_CONNECTIONS: int = Field(default=50, description="Redis max connections")

    # WebApp
    WEBAPP_PUBLIC_DIR: str = Field(default=_DEFAULT_PUBLIC_DIR, description="WebApp public directory")
    WEBAPP_SRC_DIR: str = Field(default=_DEFAULT_SRC_DIR, description="WebApp source directory")

    # File Upload Limits
    MAX_IMAGE_SIZE: int = Field(default=10 * 1024 * 1024, description="Max image size in bytes (10MB)")
    MAX_FILE_SIZE: int = Field(default=25 * 1024 * 1024, description="Max file size in bytes (25MB)")

    # EADL Settings
    EADL_CONFIDENCE_THRESHOLD: float = Field(default=0.75, description="Confidence threshold for EADL review")
    EADL_MIN_EXPERTS: int = Field(default=2, description="Minimum experts for EADL consensus")
    EADL_REVIEW_TIMEOUT_HOURS: int = Field(default=48, description="EADL review timeout in hours")

    # LLM Router
    LLM_DEFAULT_MODEL: str = Field(default="gpt-4o-mini", description="Default LLM model")
    LLM_FALLBACK_MODELS: List[str] = Field(
        default=["gpt-4o", "claude-3-5-sonnet"],
        description="Fallback models"
    )
    LLM_MAX_TOKENS: int = Field(default=4096, description="Max tokens for LLM response")
    LLM_TEMPERATURE: float = Field(default=0.3, description="LLM temperature")

    # RAG Engine
    RAG_EMBEDDING_MODEL: str = Field(default="text-embedding-3-large", description="Embedding model")
    RAG_CHUNK_SIZE: int = Field(default=512, description="Chunk size for documents")
    RAG_CHUNK_OVERLAP: int = Field(default=50, description="Chunk overlap")
    RAG_TOP_K: int = Field(default=10, description="Top K results for retrieval")
    RAG_HYBRID_ALPHA: float = Field(default=0.5, description="Hybrid search alpha (BM25 vs vector)")

    # Entity Graph
    ENTITY_GRAPH_ENABLED: bool = Field(default=True, description="Enable entity graph")
    ENTITY_EXTRACTION_MODEL: str = Field(default="gpt-4o-mini", description="Entity extraction model")

    # Payment (Zarinpal for Iran)
    ZARINPAL_MERCHANT_ID: str = Field(default="", description="Zarinpal merchant ID")
    ZARINPAL_CALLBACK_URL: str = Field(default="https://oligobot.ir/api/v1/payment/verify", description="Zarinpal callback URL")
    ZARINPAL_SANDBOX: bool = Field(default=False, description="Use Zarinpal sandbox (only honoured outside production)")

    # Admin
    ADMIN_USER_IDS: List[int] = Field(default_factory=lambda: list(_DEFAULT_ADMINS), description="Telegram user IDs with admin access")
    EXPERT_USER_IDS: List[int] = Field(default_factory=lambda: list(_DEFAULT_EXPERTS), description="Telegram user IDs with expert access")

    # Monitoring
    SENTRY_DSN: str = Field(default="", description="Sentry DSN for error tracking")
    LOG_LEVEL: str = Field(default="INFO", description="Log level")

    # Rate Limiting
    RATE_LIMIT_DEFAULT: str = Field(default="30/minute", description="Default rate limit")
    RATE_LIMIT_AUTH: str = Field(default="5/minute", description="Auth rate limit")
    RATE_LIMIT_STREAM: str = Field(default="10/minute", description="Stream rate limit")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


_INSECURE_JWT_DEFAULTS = {"", "change-me-in-production", "dev-only-insecure-secret"}


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    s = Settings()
    if s.ENVIRONMENT.lower() == "production":
        problems = []
        if s.JWT_SECRET_KEY in _INSECURE_JWT_DEFAULTS:
            problems.append("JWT_SECRET_KEY must be set to a strong random value")
        if s.DEBUG:
            problems.append("DEBUG must be false in production")
        if s.WEBAPP_DEV_LOGIN:
            problems.append("WEBAPP_DEV_LOGIN must be false in production")
        if s.ZARINPAL_SANDBOX:
            problems.append("ZARINPAL_SANDBOX must be false in production")
        if problems:
            raise RuntimeError(
                "Refusing to start with insecure production configuration:\n - " + "\n - ".join(problems)
            )
    elif not s.JWT_SECRET_KEY:
        # Local development convenience only; never usable in production.
        s.JWT_SECRET_KEY = "dev-only-insecure-secret"
    return s


# Export settings instance
settings = get_settings()


# ==========================================
# Environment-specific overrides
# ==========================================

def get_database_url() -> str:
    """Get database URL with proper driver"""
    url = settings.DATABASE_URL
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def get_redis_url() -> str:
    """Get Redis URL"""
    return settings.REDIS_URL


def is_production() -> bool:
    """Check if running in production"""
    return settings.ENVIRONMENT == "production"


def is_development() -> bool:
    """Check if running in development"""
    return settings.ENVIRONMENT == "development"


# ==========================================
# Export
# ==========================================

__all__ = [
    'Settings',
    'get_settings',
    'settings',
    'get_database_url',
    'get_redis_url',
    'is_production',
    'is_development'
]