const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });
const num = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 3 });

export const money = (v) => inr.format(Number(v) || 0);
export const qty = (v) => num.format(Number(v) || 0);

export function date(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}-${m}-${y}`;
}

export const today = () => {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

// Mirrors backend/app/billing.py so the invoice form can preview totals.
// The server recalculates everything; this is only for display.
const r2 = (x) => Math.round((x + Number.EPSILON) * 100) / 100;

export function lineAmounts({ qty, rate, discount_pct, gst_rate }, interstate) {
  const gross = r2((Number(qty) || 0) * (Number(rate) || 0));
  const discount = r2((gross * (Number(discount_pct) || 0)) / 100);
  const taxable = r2(gross - discount);
  const tax = r2((taxable * (Number(gst_rate) || 0)) / 100);
  const cgst = interstate ? 0 : r2(tax / 2);
  const sgst = interstate ? 0 : r2(tax - cgst);
  const igst = interstate ? tax : 0;
  return { gross, discount, taxable, cgst, sgst, igst, total: r2(taxable + tax) };
}

export function invoiceTotals(lines) {
  const sum = (k) => r2(lines.reduce((s, l) => s + l[k], 0));
  const exact = r2(sum("taxable") + sum("cgst") + sum("sgst") + sum("igst"));
  const grand = Math.round(exact);
  return {
    subtotal: sum("gross"),
    discount: sum("discount"),
    taxable: sum("taxable"),
    cgst: sum("cgst"),
    sgst: sum("sgst"),
    igst: sum("igst"),
    roundOff: r2(grand - exact),
    grand,
  };
}
