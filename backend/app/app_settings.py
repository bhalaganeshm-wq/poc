"""Read and write admin settings kept in the app_settings table (API keys and similar)."""
from sqlalchemy.orm import Session

from .models import AppSetting


def get_setting(db: Session, key: str) -> str:
    row = db.get(AppSetting, key)
    return row.value if row and row.value else ""


def set_setting(db: Session, key: str, value: str) -> None:
    row = db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value


def delete_setting(db: Session, key: str) -> None:
    row = db.get(AppSetting, key)
    if row is not None:
        db.delete(row)


def secret_hint(secret: str) -> str | None:
    """Show only the last 4 characters of a secret, never the whole thing."""
    if not secret:
        return None
    return f"••••{secret[-4:]}" if len(secret) >= 8 else "••••"
