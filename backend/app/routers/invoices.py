from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from ..billing import amount_in_words, compute_line, compute_totals, financial_year, payment_status
from ..database import get_db
from ..models import Company, Customer, Invoice, InvoiceItem, Payment, Product, User
from ..numbering import format_invoice_no, next_seq
from ..pdf import render_invoice_pdf
from ..querying import like_pattern
from ..schemas import InvoiceCreate, InvoiceOut, InvoiceSummary, Page, PaymentIn
from ..security import get_current_user, require_admin
from .company import get_company

router = APIRouter(prefix="/api/invoices", tags=["invoices"], dependencies=[Depends(get_current_user)])

InvoiceStatus = Literal["unpaid", "partial", "paid", "cancelled"]


def _load(db: Session, invoice_id: int) -> Invoice:
    invoice = db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(joinedload(Invoice.customer), selectinload(Invoice.items), selectinload(Invoice.payments))
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return invoice


def _out(invoice: Invoice) -> InvoiceOut:
    out = InvoiceOut.model_validate(invoice)
    out.amount_in_words = amount_in_words(invoice.grand_total)
    return out


@router.get("", response_model=Page[InvoiceSummary])
def list_invoices(
    q: str = Query(default="", max_length=100),
    status_filter: InvoiceStatus | None = Query(default=None, alias="status"),
    customer_id: int | None = None,
    fy: str | None = Query(default=None, pattern=r"^[0-9]{4}-[0-9]{2}$"),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Invoice).join(Invoice.customer)
    if q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(Invoice.invoice_no.ilike(pattern, escape="\\"), Customer.name.ilike(pattern, escape="\\"))
        )
    if status_filter:
        stmt = stmt.where(Invoice.status == status_filter)
    if customer_id:
        stmt = stmt.where(Invoice.customer_id == customer_id)
    if fy:
        stmt = stmt.where(Invoice.financial_year == fy)
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.options(joinedload(Invoice.customer))
        .order_by(Invoice.invoice_date.desc(), Invoice.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items = [
        InvoiceSummary(
            id=i.id,
            invoice_no=i.invoice_no,
            invoice_date=i.invoice_date,
            customer_id=i.customer_id,
            customer_name=i.customer.name,
            grand_total=i.grand_total,
            amount_paid=i.amount_paid,
            status=i.status,
        )
        for i in rows
    ]
    return {"items": items, "total": total}


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(body: InvoiceCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Locking the company row serialises bill creation, so two bills never race for the same number.
    company = db.scalar(select(Company).order_by(Company.id).limit(1).with_for_update()) or get_company(db)
    customer = db.get(Customer, body.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Customer not found")

    # One query for every product on the invoice, locked so concurrent bills cannot oversell stock.
    product_ids = {item.product_id for item in body.items}
    products = {
        p.id: p
        for p in db.scalars(select(Product).where(Product.id.in_(product_ids)).with_for_update())
    }
    missing = product_ids - products.keys()
    if missing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown product id(s): {sorted(missing)}")

    if not company.allow_negative_stock:
        needed: dict[int, Decimal] = {}
        for item in body.items:
            needed[item.product_id] = needed.get(item.product_id, Decimal("0")) + item.qty
        for pid, qty in needed.items():
            if products[pid].stock_qty < qty:
                p = products[pid]
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Not enough stock for {p.name}: {p.stock_qty} {p.unit} available",
                )

    interstate = bool(company.state_code and customer.state_code and company.state_code != customer.state_code)
    lines: list[InvoiceItem] = []
    amounts = []
    for item in body.items:
        product = products[item.product_id]
        rate = item.rate if item.rate is not None else product.rate
        a = compute_line(item.qty, rate, item.discount_pct, product.gst_rate, interstate)
        amounts.append(a)
        lines.append(
            InvoiceItem(
                product_id=product.id,
                description=(item.description or product.name).strip() or product.name,
                hsn_code=product.hsn_code,
                unit=product.unit,
                qty=item.qty,
                rate=rate,
                discount_pct=item.discount_pct,
                taxable_value=a.taxable,
                gst_rate=product.gst_rate,
                cgst=a.cgst,
                sgst=a.sgst,
                igst=a.igst,
                total=a.total,
            )
        )
        product.stock_qty -= item.qty

    totals = compute_totals(amounts)
    if body.amount_paid > totals.grand_total:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Amount paid is more than the invoice total")

    invoice_date = body.invoice_date or date.today()
    fy = financial_year(invoice_date)
    seq = next_seq(db, fy)
    invoice = Invoice(
        invoice_no=format_invoice_no(company.invoice_prefix, fy, seq),
        financial_year=fy,
        seq=seq,
        invoice_date=invoice_date,
        customer_id=customer.id,
        is_interstate=interstate,
        subtotal=totals.subtotal,
        discount_total=totals.discount_total,
        taxable_total=totals.taxable_total,
        cgst_total=totals.cgst_total,
        sgst_total=totals.sgst_total,
        igst_total=totals.igst_total,
        round_off=totals.round_off,
        grand_total=totals.grand_total,
        amount_paid=body.amount_paid,
        status=payment_status(totals.grand_total, body.amount_paid),
        notes=body.notes,
        created_by_id=user.id,
        items=lines,
    )
    if body.amount_paid > 0:
        invoice.payments.append(Payment(payment_date=invoice_date, amount=body.amount_paid, mode=body.payment_mode))
    db.add(invoice)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Another invoice was saved at the same moment. Please save again."
        )
    return _out(_load(db, invoice.id))


@router.get("/{invoice_id}", response_model=InvoiceOut)
def read_invoice(invoice_id: int, db: Session = Depends(get_db)):
    return _out(_load(db, invoice_id))


@router.get("/{invoice_id}/pdf")
def invoice_pdf(invoice_id: int, db: Session = Depends(get_db)):
    invoice = _load(db, invoice_id)
    pdf = render_invoice_pdf(invoice, get_company(db), amount_in_words(invoice.grand_total))
    filename = invoice.invoice_no.replace("/", "-") + ".pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{invoice_id}/payments", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def add_payment(invoice_id: int, body: PaymentIn, db: Session = Depends(get_db)):
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is cancelled")
    balance = invoice.grand_total - invoice.amount_paid
    if body.amount > balance:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Payment is more than the balance due ({balance})")
    db.add(
        Payment(
            invoice_id=invoice.id,
            payment_date=body.payment_date or date.today(),
            amount=body.amount,
            mode=body.mode,
            reference=body.reference,
        )
    )
    invoice.amount_paid += body.amount
    invoice.status = payment_status(invoice.grand_total, invoice.amount_paid)
    db.commit()
    return _out(_load(db, invoice.id))


@router.delete("/{invoice_id}/payments/{payment_id}", response_model=InvoiceOut, dependencies=[Depends(require_admin)])
def delete_payment(invoice_id: int, payment_id: int, db: Session = Depends(get_db)):
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    payment = db.get(Payment, payment_id)
    if invoice is None or payment is None or payment.invoice_id != invoice_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    invoice.amount_paid -= payment.amount
    if invoice.status != "cancelled":
        invoice.status = payment_status(invoice.grand_total, invoice.amount_paid)
    db.delete(payment)
    db.commit()
    return _out(_load(db, invoice.id))


@router.post("/{invoice_id}/cancel", response_model=InvoiceOut, dependencies=[Depends(require_admin)])
def cancel_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = _load(db, invoice_id)
    if invoice.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is already cancelled")
    product_ids = {item.product_id for item in invoice.items}
    products = {
        p.id: p for p in db.scalars(select(Product).where(Product.id.in_(product_ids)).with_for_update())
    }
    for item in invoice.items:
        products[item.product_id].stock_qty += item.qty  # return goods to stock
    invoice.status = "cancelled"
    db.commit()
    return _out(_load(db, invoice.id))
