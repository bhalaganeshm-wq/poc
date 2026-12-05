"""GST tax invoice as a PDF, generated on demand (nothing is stored)."""
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import Company, Invoice


def _m(v: Decimal) -> str:
    return f"{v:,.2f}"


def _q(v: Decimal) -> str:
    return f"{v.normalize():f}"


def render_invoice_pdf(invoice: Invoice, company: Company, words: str) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=invoice.invoice_no, author=company.name)
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["Normal"], fontSize=8.5, leading=11)
    bold = ParagraphStyle("bold", parent=small, fontName="Helvetica-Bold")
    title = ParagraphStyle("title", parent=ss["Title"], fontSize=16, spaceAfter=2)

    def p(text: str, style: ParagraphStyle = small) -> Paragraph:
        return Paragraph(escape(text or "").replace("\n", "<br/>"), style)

    story = []
    heading = "TAX INVOICE" + ("  (CANCELLED)" if invoice.status == "cancelled" else "")
    story.append(Paragraph(heading, title))

    cust = invoice.customer
    seller = f"{company.name}\n{company.address}\nGSTIN: {company.gstin or '-'}\nState: {company.state} ({company.state_code})\nPh: {company.phone}"
    buyer = f"{cust.name}\n{cust.address}\nGSTIN: {cust.gstin or 'Unregistered'}\nState: {cust.state or '-'} ({cust.state_code or '-'})\nPh: {cust.phone}"
    meta = f"Invoice No: {invoice.invoice_no}\nDate: {invoice.invoice_date:%d-%m-%Y}\nSupply: {'Inter-state (IGST)' if invoice.is_interstate else 'Intra-state (CGST+SGST)'}"
    header = Table(
        [[p("Sold by", bold), p("Billed to", bold), p("Invoice", bold)], [p(seller), p(buyer), p(meta)]],
        colWidths=[66 * mm, 66 * mm, 54 * mm],
    )
    header.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9"))]))
    story += [header, Spacer(1, 5 * mm)]

    tax_head = ["IGST"] if invoice.is_interstate else ["CGST", "SGST"]
    rows = [["#", "Description", "HSN", "Qty", "Rate", "Disc%", "Taxable", "GST%", *tax_head, "Total"]]
    for n, it in enumerate(invoice.items, 1):
        tax_cells = [_m(it.igst)] if invoice.is_interstate else [_m(it.cgst), _m(it.sgst)]
        rows.append([str(n), p(it.description), it.hsn_code, f"{_q(it.qty)} {it.unit}", _m(it.rate), _q(it.discount_pct),
                     _m(it.taxable_value), _q(it.gst_rate), *tax_cells, _m(it.total)])
    widths = [7, 46, 15, 18, 17, 11, 20, 11] + ([20] if invoice.is_interstate else [16, 16]) + [21]
    scale = 186 / sum(widths)
    items = Table(rows, colWidths=[w * scale * mm for w in widths], repeatRows=1)
    items.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story += [items, Spacer(1, 4 * mm)]

    totals = [["Sub total", _m(invoice.subtotal)], ["Discount", "-" + _m(invoice.discount_total)], ["Taxable value", _m(invoice.taxable_total)]]
    if invoice.is_interstate:
        totals.append(["IGST", _m(invoice.igst_total)])
    else:
        totals += [["CGST", _m(invoice.cgst_total)], ["SGST", _m(invoice.sgst_total)]]
    totals += [["Round off", _m(invoice.round_off)], ["Grand total (Rs.)", _m(invoice.grand_total)],
               ["Paid", _m(invoice.amount_paid)], ["Balance due", _m(invoice.grand_total - invoice.amount_paid)]]
    tt = Table(totals, colWidths=[40 * mm, 30 * mm], hAlign="RIGHT")
    grand_row = len(totals) - 3
    tt.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONT", (0, grand_row), (-1, grand_row), "Helvetica-Bold", 10),
        ("LINEABOVE", (0, grand_row), (-1, grand_row), 0.6, colors.grey),
        ("LINEBELOW", (0, grand_row), (-1, grand_row), 0.6, colors.grey),
    ]))
    story += [tt, Spacer(1, 3 * mm), p(f"Amount in words: {words}", bold), Spacer(1, 4 * mm)]

    if company.bank_account:
        story.append(p(f"Bank: {company.bank_name}   A/c: {company.bank_account}   IFSC: {company.bank_ifsc}"))
    if invoice.notes:
        story.append(p(f"Notes: {invoice.notes}"))
    if company.terms:
        story += [Spacer(1, 2 * mm), p(f"Terms: {company.terms}")]
    story += [Spacer(1, 14 * mm), p(f"For {company.name}\n\nAuthorised Signatory", bold)]

    doc.build(story)
    return buf.getvalue()
