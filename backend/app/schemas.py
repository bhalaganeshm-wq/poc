"""Request and response shapes. Every input is validated here before it reaches the database."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, StringConstraints, field_validator

from .billing import GST_RATES

# Decimals go over the wire as JSON numbers so the frontend can do arithmetic directly.
Num = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

GSTIN_PATTERN = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"
STATE_CODE_PATTERN = r"^[0-9]{2}$"
Unit = Literal["m", "pcs", "kg", "set", "roll", "yard"]
PaymentMode = Literal["cash", "upi", "card", "bank", "cheque"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _blank_to_none(v: object) -> object:
    if isinstance(v, str):
        return v.strip().upper() or None
    return v


Gstin = Annotated[Annotated[str, StringConstraints(pattern=GSTIN_PATTERN)] | None, BeforeValidator(_blank_to_none)]
OptStateCode = Annotated[
    Annotated[str, StringConstraints(pattern=STATE_CODE_PATTERN)] | None, BeforeValidator(_blank_to_none)
]


# ---------- auth / users ----------

class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=72)


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool


class UserCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,50}$")
    full_name: str = Field(default="", max_length=100)
    password: str = Field(min_length=8, max_length=72)
    role: Literal["admin", "staff"] = "staff"


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=100)
    role: Literal["admin", "staff"] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=72)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


# ---------- company ----------

class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    address: str = Field(default="", max_length=500)
    gstin: Gstin = None
    state: str = Field(default="", max_length=60)
    state_code: str = Field(pattern=STATE_CODE_PATTERN)
    phone: str = Field(default="", max_length=20)
    email: str = Field(default="", max_length=120)
    bank_name: str = Field(default="", max_length=100)
    bank_account: str = Field(default="", max_length=30)
    bank_ifsc: str = Field(default="", max_length=11)
    invoice_prefix: str = Field(default="INV", pattern=r"^[A-Za-z0-9-]{1,10}$")
    terms: str = Field(default="", max_length=1000)
    allow_negative_stock: bool = False


class CompanyOut(CompanyIn, ORM):
    id: int


# ---------- customers ----------

class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    gstin: Gstin = None
    phone: str = Field(default="", max_length=20)
    email: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=500)
    state: str = Field(default="", max_length=60)
    state_code: OptStateCode = None


class CustomerOut(ORM):
    id: int
    name: str
    gstin: str | None
    phone: str
    email: str
    address: str
    state: str
    state_code: str | None


# ---------- products ----------

class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str = Field(default="", max_length=60)
    hsn_code: str = Field(default="", pattern=r"^([0-9]{4,8})?$")
    unit: Unit = "m"
    rate: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    gst_rate: Decimal = Decimal("5")
    stock_qty: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=3)
    low_stock_alert: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=3)

    @field_validator("gst_rate")
    @classmethod
    def _valid_gst(cls, v: Decimal) -> Decimal:
        if v not in GST_RATES:
            raise ValueError("GST rate must be one of 0, 5, 12, 18, 28")
        return v


class ProductOut(ORM):
    id: int
    name: str
    category: str
    hsn_code: str
    unit: str
    rate: Num
    gst_rate: Num
    stock_qty: Num
    low_stock_alert: Num


# ---------- invoices ----------

class InvoiceItemIn(BaseModel):
    product_id: int = Field(gt=0)
    qty: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    rate: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    discount_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    description: str | None = Field(default=None, max_length=200)


class InvoiceCreate(BaseModel):
    customer_id: int = Field(gt=0)
    invoice_date: date | None = None
    items: list[InvoiceItemIn] = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=1000)
    amount_paid: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    payment_mode: PaymentMode = "cash"


class InvoiceItemOut(ORM):
    id: int
    product_id: int
    description: str
    hsn_code: str
    unit: str
    qty: Num
    rate: Num
    discount_pct: Num
    taxable_value: Num
    gst_rate: Num
    cgst: Num
    sgst: Num
    igst: Num
    total: Num


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    mode: PaymentMode = "cash"
    reference: str = Field(default="", max_length=100)
    payment_date: date | None = None


class PaymentOut(ORM):
    id: int
    payment_date: date
    amount: Num
    mode: str
    reference: str


class InvoiceSummary(ORM):
    id: int
    invoice_no: str
    invoice_date: date
    customer_id: int
    customer_name: str
    grand_total: Num
    amount_paid: Num
    status: str


class InvoiceOut(ORM):
    id: int
    invoice_no: str
    invoice_date: date
    is_interstate: bool
    subtotal: Num
    discount_total: Num
    taxable_total: Num
    cgst_total: Num
    sgst_total: Num
    igst_total: Num
    round_off: Num
    grand_total: Num
    amount_paid: Num
    status: str
    notes: str
    created_at: datetime
    customer: CustomerOut
    items: list[InvoiceItemOut]
    payments: list[PaymentOut]
    amount_in_words: str = ""


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
