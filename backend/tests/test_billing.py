from datetime import date
from decimal import Decimal as D

from app.billing import amount_in_words, compute_line, compute_totals, financial_year, payment_status


def test_intra_state_line_splits_tax_evenly():
    a = compute_line(D("10"), D("250"), D("10"), D("5"), interstate=False)
    assert a.gross == D("2500.00")
    assert a.discount == D("250.00")
    assert a.taxable == D("2250.00")
    assert a.cgst == D("56.25") and a.sgst == D("56.25") and a.igst == 0
    assert a.total == D("2362.50")


def test_odd_paise_tax_split_still_adds_up():
    a = compute_line(D("1"), D("100.10"), D("0"), D("5"), interstate=False)
    assert a.cgst + a.sgst == D("5.01")


def test_inter_state_line_uses_igst():
    a = compute_line(D("2.5"), D("400"), D("0"), D("12"), interstate=True)
    assert a.igst == D("120.00") and a.cgst == 0 and a.sgst == 0


def test_totals_round_to_rupee():
    lines = [compute_line(D("1"), D("99.99"), D("0"), D("5"), False)]
    t = compute_totals(lines)
    assert t.grand_total == D("105.00")
    assert t.round_off == D("0.01")


def test_financial_year():
    assert financial_year(date(2026, 3, 31)) == "2025-26"
    assert financial_year(date(2026, 4, 1)) == "2026-27"


def test_amount_in_words_indian_numbering():
    assert amount_in_words(D("12345678.50")) == (
        "Rupees One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight and Fifty Paise Only"
    )
    assert amount_in_words(D("0")) == "Rupees Zero Only"


def test_payment_status():
    assert payment_status(D("100"), D("0")) == "unpaid"
    assert payment_status(D("100"), D("40")) == "partial"
    assert payment_status(D("100"), D("100")) == "paid"
