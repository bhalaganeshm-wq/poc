from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..gstin import LookupError_, gstin_lookup, is_valid
from ..models import Customer
from ..schemas import CustomerOut
from ..security import get_current_user

router = APIRouter(prefix="/api/gstin", tags=["gstin"], dependencies=[Depends(get_current_user)])


@router.get("/{gstin}")
def lookup(gstin: str, fetch: bool = False, db: Session = Depends(get_db)):
    """Check a GSTIN. Always: format, check digit, state, PAN, and whether it is already a customer.
    With fetch=true and an API key configured: registered name, address and status."""
    gstin = gstin.strip().upper()
    if not is_valid(gstin):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid GSTIN: the format or check digit is wrong")

    existing = db.scalar(select(Customer).where(Customer.gstin == gstin).limit(1))
    result = {
        "gstin": gstin,
        "state_code": gstin[:2],
        "pan": gstin[2:12],
        "existing_customer": CustomerOut.model_validate(existing).model_dump() if existing else None,
        "lookup_available": gstin_lookup.configured,
        "details": None,
        "lookup_error": None,
    }
    if fetch:
        if not gstin_lookup.configured:
            result["lookup_error"] = "Online lookup is not set up (GSTIN_API_KEY). Enter name and address by hand."
        else:
            try:
                result["details"] = gstin_lookup.fetch(gstin)
            except LookupError_ as e:
                result["lookup_error"] = str(e)
    return result
