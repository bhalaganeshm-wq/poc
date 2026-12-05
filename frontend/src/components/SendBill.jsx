import { useState } from "react";
import { api } from "../api";
import { useLoader } from "../hooks";
import { billMessage, canShareFiles, normalizePhone, sharePdf, smsUrl, whatsappUrl } from "../share";
import { Alert } from "./ui";

// "Send to customer" panel on a bill: WhatsApp, SMS, or share the PDF from the shop's phone.
export default function SendBill({ invoice, company }) {
  const [phone, setPhone] = useState(invoice.customer.phone || "");
  const [text, setText] = useState(() => billMessage(invoice, company));
  const [error, setError] = useState("");
  const [sent, setSent] = useState("");
  const [sending, setSending] = useState(false);
  const { data: sms } = useLoader(() => api.get("/sms/status"), []);
  const valid = Boolean(normalizePhone(phone));
  const filename = `${invoice.invoice_no.replaceAll("/", "-")}.pdf`;

  async function sendSms() {
    setError("");
    setSent("");
    setSending(true);
    try {
      const r = await api.post(`/sms/invoice/${invoice.id}`, { phone, message: text });
      setSent(`SMS sent to ${r.to} through your phone.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setSending(false);
    }
  }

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
      <Alert kind="success">{sent}</Alert>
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
        {sms?.enabled && (
          <button type="button" className="btn btn-primary" onClick={sendSms} disabled={!valid || sending}>
            {sending ? "Sending…" : "Send SMS now"}
          </button>
        )}
        <a className="btn btn-ghost" href={smsUrl(phone, text)}>{sms?.enabled ? "Open in SMS app" : "SMS"}</a>
        {canShareFiles() && <button type="button" className="btn btn-ghost" onClick={share}>Share PDF…</button>}
      </div>
      <p className="muted small">
        Messages go from your own WhatsApp or phone, so there's no gateway cost.
        {sms?.enabled
          ? " Send SMS now sends straight away through your connected Android phone."
          : " SMS opens your messaging app. An admin can connect a phone in Settings → SMS gateway to send directly."}
        {" "}Share PDF attaches the bill on phones that support it.
      </p>
    </section>
  );
}
