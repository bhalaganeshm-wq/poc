from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..app_settings import delete_setting, get_setting, secret_hint, set_setting
from ..database import get_db
from ..models import Invoice
from ..security import get_current_user, require_admin
from ..sms import SmsError, normalize_indian_mobile, send_sms

KEY = "textbee_api_key"
DEVICE = "textbee_device_id"

settings_router = APIRouter(prefix="/api/settings/sms", tags=["sms"], dependencies=[Depends(require_admin)])
router = APIRouter(prefix="/api/sms", tags=["sms"], dependencies=[Depends(get_current_user)])


class SmsSettingsIn(BaseModel):
    api_key: str | None = Field(default=None, min_length=4, max_length=200, pattern=r"^[A-Za-z0-9_\-.]+$")
    device_id: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9_\-]*$")


class TestIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)


class InvoiceSmsIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    message: str = Field(min_length=1, max_length=1000)


def _status(db: Session) -> dict:
    key = get_setting(db, KEY)
    return {"configured": bool(key), "hint": secret_hint(key), "device_id": get_setting(db, DEVICE)}


def _send(db: Session, phone: str, message: str) -> dict:
    key = get_setting(db, KEY)
    if not key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SMS gateway is not set up. An admin can add it in Settings → SMS gateway.")
    if not normalize_indian_mobile(phone):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Not a valid Indian mobile number")
    try:
        return send_sms(key, get_setting(db, DEVICE), phone, message)
    except SmsError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


# Admin settings. The key is a secret: only whether it is set and its last 4 characters are returned.
@settings_router.get("")
def sms_settings(db: Session = Depends(get_db)):
    return _status(db)


@settings_router.put("")
def save_sms_settings(body: SmsSettingsIn, db: Session = Depends(get_db)):
    if body.api_key:
        set_setting(db, KEY, body.api_key)
    elif not get_setting(db, KEY):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Enter the API key")
    if body.device_id:
        set_setting(db, DEVICE, body.device_id)
    else:
        delete_setting(db, DEVICE)
    db.commit()
    return _status(db)


@settings_router.delete("")
def remove_sms_settings(db: Session = Depends(get_db)):
    delete_setting(db, KEY)
    delete_setting(db, DEVICE)
    db.commit()
    return _status(db)


@settings_router.post("/test")
def send_test(body: TestIn, db: Session = Depends(get_db)):
    return _send(db, body.phone, "Test message from your Textiles Billing software. SMS is working.")


# Any signed-in user
@router.get("/status")
def sms_status(db: Session = Depends(get_db)):
    return {"enabled": bool(get_setting(db, KEY))}


@router.post("/invoice/{invoice_id}")
def send_invoice_sms(invoice_id: int, body: InvoiceSmsIn, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is cancelled")
    return _send(db, body.phone, body.message)
