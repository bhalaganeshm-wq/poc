from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..billing import financial_year
from ..database import get_db
from ..models import Customer, Invoice, Product
from ..numbering import format_invoice_no, next_seq
from ..security import get_current_user
from .company import get_company

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])

ACTIVE = Invoice.status != "cancelled"


def _sum(db: Session, *conditions) -> float:
    value = db.scalar(select(func.coalesce(func.sum(Invoice.grand_total), 0)).where(ACTIVE, *conditions))
    return float(value or 0)


@router.get("")
def summary(db: Session = Depends(get_db)):
    today = date.today()
    month_start = today.replace(day=1)
    chart_start = today - timedelta(days=13)
    fy = financial_year(today)

    outstanding = db.scalar(
        select(func.coalesce(func.sum(Invoice.grand_total - Invoice.amount_paid), 0)).where(
            Invoice.status.in_(["unpaid", "partial"])
        )
    )
    daily = dict(
        db.execute(
            select(Invoice.invoice_date, func.sum(Invoice.grand_total))
            .where(ACTIVE, Invoice.invoice_date >= chart_start)
            .group_by(Invoice.invoice_date)
        ).all()
    )
    recent = db.scalars(
        select(Invoice).options(joinedload(Invoice.customer)).order_by(Invoice.id.desc()).limit(6)
    ).all()
    low_stock = db.scalars(
        select(Product).where(Product.stock_qty <= Product.low_stock_alert).order_by(Product.stock_qty).limit(8)
    ).all()

    return {
        "financial_year": fy,
        "fy_sales": _sum(db, Invoice.financial_year == fy),
        "next_invoice_no": format_invoice_no(get_company(db).invoice_prefix, fy, next_seq(db, fy)),
        "today_sales": _sum(db, Invoice.invoice_date == today),
        "month_sales": _sum(db, Invoice.invoice_date >= month_start),
        "month_invoices": db.scalar(select(func.count(Invoice.id)).where(ACTIVE, Invoice.invoice_date >= month_start)),
        "outstanding": float(outstanding or Decimal("0")),
        "customer_count": db.scalar(select(func.count(Customer.id))),
        "product_count": db.scalar(select(func.count(Product.id))),
        "daily_sales": [
            {"date": (chart_start + timedelta(days=i)).isoformat(),
             "total": float(daily.get(chart_start + timedelta(days=i), 0) or 0)}
            for i in range(14)
        ],
        "recent_invoices": [
            {"id": i.id, "invoice_no": i.invoice_no, "customer_name": i.customer.name,
             "grand_total": float(i.grand_total), "status": i.status, "invoice_date": i.invoice_date.isoformat()}
            for i in recent
        ],
        "low_stock": [
            {"id": p.id, "name": p.name, "stock_qty": float(p.stock_qty), "unit": p.unit} for p in low_stock
        ],
    }
