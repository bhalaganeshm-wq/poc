from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..gstin import LookupError_, gstin_lookup, is_valid
from ..models import AppSetting, Customer
from ..schemas import CustomerOut
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/gstin", tags=["gstin"], dependencies=[Depends(get_current_user)])
key_router = APIRouter(prefix="/api/settings/gstin-key", tags=["gstin"], dependencies=[Depends(require_admin)])

KEY_NAME = "gstin_api_key"


def lookup_key(db: Session) -> tuple[str, str | None]:
    """The key saved in Settings wins; otherwise the GSTIN_API_KEY environment variable."""
    saved = db.get(AppSetting, KEY_NAME)
    if saved and saved.value:
        return saved.value, "settings"
    env = get_settings().gstin_api_key
    return (env, "environment") if env else ("", None)


def _key_status(db: Session) -> dict:
    key, source = lookup_key(db)
    return {"configured": bool(key), "source": source, "hint": f"••••{key[-4:]}" if len(key) >= 8 else ("••••" if key else None)}


class KeyIn(BaseModel):
    api_key: str = Field(min_length=4, max_length=200, pattern=r"^[A-Za-z0-9_\-.]+$")


# The key is a secret: these routes never return it, only whether one is set and its last 4 characters.
@key_router.get("")
def key_status(db: Session = Depends(get_db)):
    return _key_status(db)


@key_router.put("")
def save_key(body: KeyIn, db: Session = Depends(get_db)):
    row = db.get(AppSetting, KEY_NAME)
    if row is None:
        db.add(AppSetting(key=KEY_NAME, value=body.api_key))
    else:
        row.value = body.api_key
    db.commit()
    return _key_status(db)


@key_router.delete("")
def remove_key(db: Session = Depends(get_db)):
    row = db.get(AppSetting, KEY_NAME)
    if row is not None:
        db.delete(row)
        db.commit()
    return _key_status(db)


@router.get("/{gstin}")
def lookup(gstin: str, fetch: bool = False, db: Session = Depends(get_db)):
    """Check a GSTIN. Always: format, check digit, state, PAN, and whether it is already a customer.
    With fetch=true and a lookup key set: registered name, address and status."""
    gstin = gstin.strip().upper()
    if not is_valid(gstin):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid GSTIN: the format or check digit is wrong")

    key, _ = lookup_key(db)
    existing = db.scalar(select(Customer).where(Customer.gstin == gstin).limit(1))
    result = {
        "gstin": gstin,
        "state_code": gstin[:2],
        "pan": gstin[2:12],
        "existing_customer": CustomerOut.model_validate(existing).model_dump() if existing else None,
        "lookup_available": bool(key),
        "details": None,
        "lookup_error": None,
    }
    if fetch:
        if not key:
            result["lookup_error"] = "Online lookup is not set up. An admin can add the key in Settings → GSTIN lookup."
        else:
            try:
                result["details"] = gstin_lookup.fetch(gstin, key)
            except LookupError_ as e:
                result["lookup_error"] = str(e)
    return result
