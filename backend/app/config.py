"""Application settings, read once from environment variables."""
import logging
import os
import secrets
from functools import lru_cache

log = logging.getLogger("textiles.config")


class Settings:
    def __init__(self) -> None:
        self.env = os.getenv("APP_ENV", "development").lower()
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./textiles.db")
        self.token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "480"))
        self.admin_username = os.getenv("ADMIN_USERNAME", "admin")
        self.admin_password = os.getenv("ADMIN_PASSWORD", "")
        self.static_dir = os.getenv("STATIC_DIR", "")
        # Optional GSTIN lookup (name + address). Free trial key: https://gstincheck.co.in
        self.gstin_api_key = os.getenv("GSTIN_API_KEY", "")
        self.gstin_api_url = os.getenv("GSTIN_API_URL", "https://sheet.gstincheck.co.in/check/{key}/{gstin}")
        self.cors_origins = [
            o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()
        ]

        secret = os.getenv("SECRET_KEY", "")
        if len(secret) < 32:
            if self.is_production:
                raise RuntimeError(
                    "SECRET_KEY must be set to a random value of at least 32 characters in production."
                )
            log.warning("SECRET_KEY not set; using a random key (sessions reset on restart).")
            secret = secrets.token_urlsafe(48)
        self.secret_key = secret

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def cookie_secure(self) -> bool:
        return self.is_production


@lru_cache
def get_settings() -> Settings:
    return Settings()
