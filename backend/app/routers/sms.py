from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..app_settings import delete_setting, get_setting, secret_hint, set_setting
from ..database import get_db
from ..models import Invoice
from ..security import get_current_user, require_admin
from ..sms import SmsConfig, SmsError, normalize_indian_mobile, send_sms

PROVIDER = "sms_provider"
TB_KEY, TB_DEVICE = "textbee_api_key", "textbee_device_id"
TW_SID, TW_TOKEN, TW_FROM = "twilio_account_sid", "twilio_auth_token", "twilio_from"
ALL_KEYS = (PROVIDER, TB_KEY, TB_DEVICE, TW_SID, TW_TOKEN, TW_FROM)

settings_router = APIRouter(prefix="/api/settings/sms", tags=["sms"], dependencies=[Depends(require_admin)])
router = APIRouter(prefix="/api/sms", tags=["sms"], dependencies=[Depends(get_current_user)])


class SmsSettingsIn(BaseModel):
    provider: Literal["textbee", "twilio"] = "textbee"
    # Secrets are optional on update: leaving them blank keeps the saved value.
    api_key: str | None = Field(default=None, min_length=4, max_length=200, pattern=r"^[A-Za-z0-9_\-.]+$")
    device_id: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9_\-]*$")
    account_sid: str = Field(default="", pattern=r"^(AC[0-9a-fA-F]{32})?$")
    auth_token: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{32}$")
    from_number: str = Field(default="", pattern=r"^(\+[1-9][0-9]{6,14}|MG[0-9a-fA-F]{32})?$")


class TestIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)


class InvoiceSmsIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    message: str = Field(min_length=1, max_length=1000)


def load_config(db: Session) -> SmsConfig:
    return SmsConfig(
        provider=get_setting(db, PROVIDER) or "textbee",
        textbee_key=get_setting(db, TB_KEY),
        textbee_device=get_setting(db, TB_DEVICE),
        twilio_sid=get_setting(db, TW_SID),
        twilio_token=get_setting(db, TW_TOKEN),
        twilio_from=get_setting(db, TW_FROM),
    )


def _status(db: Session) -> dict:
    cfg = load_config(db)
    return {
        "provider": cfg.provider,
        "configured": cfg.ready,
        "textbee": {"configured": bool(cfg.textbee_key), "hint": secret_hint(cfg.textbee_key), "device_id": cfg.textbee_device},
        "twilio": {"account_sid": cfg.twilio_sid, "token_hint": secret_hint(cfg.twilio_token), "from_number": cfg.twilio_from},
    }


def _send(db: Session, phone: str, message: str) -> dict:
    if not normalize_indian_mobile(phone):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Not a valid Indian mobile number")
    cfg = load_config(db)
    if not cfg.ready:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SMS gateway is not set up. An admin can add it in Settings → SMS gateway.")
    try:
        return send_sms(cfg, phone, message)
    except SmsError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


# Admin settings. Secrets (API key, auth token) are never returned, only their last 4 characters.
@settings_router.get("")
def sms_settings(db: Session = Depends(get_db)):
    return _status(db)


@settings_router.put("")
def save_sms_settings(body: SmsSettingsIn, db: Session = Depends(get_db)):
    if body.provider == "textbee":
        if body.api_key:
            set_setting(db, TB_KEY, body.api_key)
        elif not get_setting(db, TB_KEY):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Enter the textbee API key")
        if body.device_id:
            set_setting(db, TB_DEVICE, body.device_id)
        else:
            delete_setting(db, TB_DEVICE)
    else:
        if not body.account_sid or not body.from_number:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Enter the Twilio Account SID and the From number")
        if body.auth_token:
            set_setting(db, TW_TOKEN, body.auth_token)
        elif not get_setting(db, TW_TOKEN):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Enter the Twilio Auth Token")
        set_setting(db, TW_SID, body.account_sid)
        set_setting(db, TW_FROM, body.from_number)
    set_setting(db, PROVIDER, body.provider)
    db.commit()
    return _status(db)


@settings_router.delete("")
def remove_sms_settings(db: Session = Depends(get_db)):
    for key in ALL_KEYS:
        delete_setting(db, key)
    db.commit()
    return _status(db)


@settings_router.post("/test")
def send_test(body: TestIn, db: Session = Depends(get_db)):
    return _send(db, body.phone, "Test message from your Textiles Billing software. SMS is working.")


# Any signed-in user
@router.get("/status")
def sms_status(db: Session = Depends(get_db)):
    return {"enabled": load_config(db).ready}


@router.post("/invoice/{invoice_id}")
def send_invoice_sms(invoice_id: int, body: InvoiceSmsIn, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is cancelled")
    return _send(db, body.phone, body.message)
