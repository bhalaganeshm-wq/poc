"""Pure GST billing maths. No database access, so it is easy to test."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

TWO = Decimal("0.01")
ZERO = Decimal("0")
GST_RATES = {Decimal("0"), Decimal("5"), Decimal("12"), Decimal("18"), Decimal("28")}


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class LineAmounts:
    gross: Decimal
    discount: Decimal
    taxable: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total: Decimal


def compute_line(qty: Decimal, rate: Decimal, discount_pct: Decimal, gst_rate: Decimal, interstate: bool) -> LineAmounts:
    gross = money(qty * rate)
    discount = money(gross * discount_pct / 100)
    taxable = gross - discount
    tax = money(taxable * gst_rate / 100)
    if interstate:
        cgst = sgst = ZERO
        igst = tax
    else:
        # Split so CGST + SGST always equals the full tax, even when it is an odd number of paise.
        cgst = money(tax / 2)
        sgst = tax - cgst
        igst = ZERO
    return LineAmounts(gross, discount, taxable, cgst, sgst, igst, taxable + cgst + sgst + igst)


@dataclass(frozen=True)
class Totals:
    subtotal: Decimal
    discount_total: Decimal
    taxable_total: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    round_off: Decimal
    grand_total: Decimal


def compute_totals(lines: list[LineAmounts]) -> Totals:
    subtotal = sum((l.gross for l in lines), ZERO)
    discount = sum((l.discount for l in lines), ZERO)
    taxable = sum((l.taxable for l in lines), ZERO)
    cgst = sum((l.cgst for l in lines), ZERO)
    sgst = sum((l.sgst for l in lines), ZERO)
    igst = sum((l.igst for l in lines), ZERO)
    exact = taxable + cgst + sgst + igst
    grand = exact.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return Totals(subtotal, discount, taxable, cgst, sgst, igst, money(grand - exact), money(grand))


def payment_status(grand_total: Decimal, paid: Decimal) -> str:
    if paid >= grand_total:
        return "paid"
    if paid > 0:
        return "partial"
    return "unpaid"


def financial_year(d: date) -> str:
    """Indian financial year, April to March, e.g. 2026-27."""
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{str(start + 1)[-2:]}"


_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen",
]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _below_hundred(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return (_TENS[n // 10] + " " + _ONES[n % 10]).strip()


def _below_thousand(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(_ONES[hundreds] + " Hundred")
    if rest:
        parts.append(_below_hundred(rest))
    return " ".join(parts)


def _int_to_words(n: int) -> str:
    """Indian numbering: crore, lakh, thousand."""
    if n == 0:
        return "Zero"
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    if crore:
        parts.append(_int_to_words(crore) + " Crore")
    if lakh:
        parts.append(_below_hundred(lakh) + " Lakh")
    if thousand:
        parts.append(_below_hundred(thousand) + " Thousand")
    if n:
        parts.append(_below_thousand(n))
    return " ".join(parts)


def amount_in_words(amount: Decimal) -> str:
    amount = money(amount)
    rupees = int(amount)
    paise = int((amount - rupees) * 100)
    words = f"Rupees {_int_to_words(rupees)}"
    if paise:
        words += f" and {_below_hundred(paise)} Paise"
    return words + " Only"
