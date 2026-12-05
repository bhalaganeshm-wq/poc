from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..billing import financial_year
from ..database import get_db
from ..models import Invoice, InvoiceSeries
from ..numbering import format_invoice_no, last_used_seq, next_seq
from ..schemas import NumberingUpdate
from ..security import get_current_user, require_admin
from .company import get_company

router = APIRouter(prefix="/api/numbering", tags=["numbering"], dependencies=[Depends(get_current_user)])


def _year_info(db: Session, prefix: str, fy: str) -> dict:
    last = last_used_seq(db, fy)
    nxt = next_seq(db, fy)
    return {
        "financial_year": fy,
        "last_invoice_no": format_invoice_no(prefix, fy, last) if last else None,
        "next_seq": nxt,
        "next_invoice_no": format_invoice_no(prefix, fy, nxt),
    }


@router.get("")
def numbering(invoice_date: date | None = None, db: Session = Depends(get_db)):
    """Numbering for the year of `invoice_date` (default today), next year, and every year with bills."""
    prefix = get_company(db).invoice_prefix
    current = financial_year(date.today())
    start = int(current[:4])
    upcoming = f"{start + 1}-{str(start + 2)[-2:]}"
    used = db.execute(
        select(Invoice.financial_year, func.count(Invoice.id)).group_by(Invoice.financial_year)
    ).all()
    counts = dict(used)
    years = sorted({current, upcoming, *counts}, reverse=True)
    return {
        "prefix": prefix,
        "current_financial_year": current,
        "selected": _year_info(db, prefix, financial_year(invoice_date or date.today())),
        "years": [{**_year_info(db, prefix, fy), "bill_count": counts.get(fy, 0)} for fy in years],
    }


@router.put("", dependencies=[Depends(require_admin)])
def set_next_number(body: NumberingUpdate, db: Session = Depends(get_db)):
    last = last_used_seq(db, body.financial_year)
    if body.next_seq <= last:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Numbers up to {last} are already used in {body.financial_year}. Choose {last + 1} or higher.",
        )
    series = db.get(InvoiceSeries, body.financial_year)
    if series is None:
        db.add(InvoiceSeries(financial_year=body.financial_year, next_seq=body.next_seq))
    else:
        series.next_seq = body.next_seq
    db.commit()
    return _year_info(db, get_company(db).invoice_prefix, body.financial_year)
