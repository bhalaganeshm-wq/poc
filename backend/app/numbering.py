"""Bill numbers: PREFIX/FY/0001, restarting every financial year (1 April)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Invoice, InvoiceSeries


def format_invoice_no(prefix: str, fy: str, seq: int) -> str:
    return f"{prefix}/{fy}/{seq:04d}"


def last_used_seq(db: Session, fy: str) -> int:
    return db.scalar(select(func.max(Invoice.seq)).where(Invoice.financial_year == fy)) or 0


def next_seq(db: Session, fy: str) -> int:
    """The admin's chosen next number for the year, but never a number already used."""
    chosen = db.scalar(select(InvoiceSeries.next_seq).where(InvoiceSeries.financial_year == fy)) or 1
    return max(chosen, last_used_seq(db, fy) + 1)
