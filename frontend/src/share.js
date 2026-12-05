// Send a bill from the shop's own phone: WhatsApp, SMS app, or the phone's share sheet.
// Nothing goes through a paid gateway, so no DLT registration or per-message cost.
import { date, money } from "./format";

// Indian mobile numbers -> 91XXXXXXXXXX. Returns "" when the number can't be used.
export function normalizePhone(raw) {
  let d = (raw || "").replace(/\D/g, "");
  if (d.length === 11 && d.startsWith("0")) d = d.slice(1);
  if (d.length === 10) d = `91${d}`;
  return /^91[6-9][0-9]{9}$/.test(d) ? d : "";
}

export function billMessage(inv, company) {
  const balance = Math.round((inv.grand_total - inv.amount_paid) * 100) / 100;
  const lines = [
    `Dear ${inv.customer.name},`,
    `Thank you for shopping at ${company.name}.`,
    `Bill No: ${inv.invoice_no}`,
    `Date: ${date(inv.invoice_date)}`,
    `Amount: ${money(inv.grand_total)}`,
  ];
  if (inv.amount_paid > 0) lines.push(`Paid: ${money(inv.amount_paid)}`);
  lines.push(balance > 0 ? `Balance due: ${money(balance)}` : "Status: Fully paid");
  if (balance > 0 && company.bank_account) {
    lines.push(`Pay to: ${company.bank_name} A/c ${company.bank_account} IFSC ${company.bank_ifsc}`);
  }
  if (company.phone) lines.push(`For queries: ${company.phone}`);
  return lines.join("\n");
}

export function whatsappUrl(phone, text) {
  const n = normalizePhone(phone);
  // Without a number WhatsApp asks which contact to send to.
  return `https://wa.me/${n}?text=${encodeURIComponent(text)}`;
}

export function smsUrl(phone, text) {
  const n = normalizePhone(phone);
  return `sms:${n ? `+${n}` : ""}?body=${encodeURIComponent(text)}`;
}

// Phones (and some desktops) can share a file straight into WhatsApp, Gmail, etc.
export async function sharePdf(path, filename, text) {
  const res = await fetch(`/api${path}`, { credentials: "same-origin" });
  if (!res.ok) throw new Error(`Could not get the PDF (${res.status})`);
  const file = new File([await res.blob()], filename, { type: "application/pdf" });
  if (!navigator.canShare?.({ files: [file] })) {
    throw new Error("This browser can't share files. Use Download PDF and attach it in WhatsApp instead.");
  }
  try {
    await navigator.share({ files: [file], text, title: filename });
  } catch (e) {
    if (e.name !== "AbortError") throw e; // user closed the share sheet
  }
}

export const canShareFiles = () => typeof navigator !== "undefined" && typeof navigator.canShare === "function";
