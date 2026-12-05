import { useState } from "react";
import { billMessage, canShareFiles, normalizePhone, sharePdf, smsUrl, whatsappUrl } from "../share";
import { Alert } from "./ui";

// "Send to customer" panel on a bill: WhatsApp, SMS, or share the PDF from the shop's phone.
export default function SendBill({ invoice, company }) {
  const [phone, setPhone] = useState(invoice.customer.phone || "");
  const [text, setText] = useState(() => billMessage(invoice, company));
  const [error, setError] = useState("");
  const valid = Boolean(normalizePhone(phone));
  const filename = `${invoice.invoice_no.replaceAll("/", "-")}.pdf`;

  async function share() {
    setError("");
    try {
      await sharePdf(`/invoices/${invoice.id}/pdf`, filename, text);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <section className="card no-print send-bill">
      <h2>Send to customer</h2>
      <Alert>{error}</Alert>
      <div className="send-grid">
        <label className="field">
          <span className="field-label">Mobile number</span>
          <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" maxLength={20} placeholder="98765 43210" />
          <span className={`field-hint ${phone && !valid ? "text-danger" : ""}`}>
            {phone && !valid ? "Not a valid Indian mobile number. WhatsApp will ask for the contact." : "Taken from the customer. Change it here for this message only."}
          </span>
        </label>
        <label className="field">
          <span className="field-label">Message</span>
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} />
        </label>
      </div>
      <div className="send-actions">
        <a className="btn btn-whatsapp" href={whatsappUrl(phone, text)} target="_blank" rel="noopener noreferrer">WhatsApp</a>
        <a className="btn btn-ghost" href={smsUrl(phone, text)}>SMS</a>
        {canShareFiles() && <button type="button" className="btn btn-ghost" onClick={share}>Share PDF…</button>}
      </div>
      <p className="muted small">
        Messages go from your own WhatsApp or phone, so there's no cost and no sign-up. SMS opens your messaging app,
        which works best on a phone. Share PDF attaches the bill on phones that support it.
      </p>
    </section>
  );
}
