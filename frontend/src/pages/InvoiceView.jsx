import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, downloadFile } from "../api";
import { useAuth } from "../auth";
import SendBill from "../components/SendBill";
import { Alert, Field, Modal, StatusBadge } from "../components/ui";
import { PAYMENT_MODES } from "../constants";
import { date, money, qty, today } from "../format";
import { useLoader } from "../hooks";

export default function InvoiceView() {
  const { id } = useParams();
  const { isAdmin } = useAuth();
  const { data, setData, error } = useLoader(() => Promise.all([api.get(`/invoices/${id}`), api.get("/company")]), [id]);
  const [actionError, setActionError] = useState("");
  const [paying, setPaying] = useState(false);

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <p className="muted">Loading…</p>;
  const [inv, company] = data;
  const setInv = (next) => setData([next, company]);
  const balance = Math.round((inv.grand_total - inv.amount_paid) * 100) / 100;
  const igst = inv.is_interstate;

  async function act(fn) {
    setActionError("");
    try {
      setInv(await fn());
    } catch (e) {
      setActionError(e.message);
    }
  }

  return (
    <>
      <div className="page-head no-print">
        <h1>{inv.invoice_no} <StatusBadge status={inv.status} /></h1>
        <div className="page-actions">
          <Link className="btn btn-ghost" to="/invoices">← All invoices</Link>
          <button className="btn btn-ghost" onClick={() => window.print()}>Print</button>
          <button className="btn btn-ghost" onClick={() => downloadFile(`/invoices/${inv.id}/pdf`, `${inv.invoice_no.replaceAll("/", "-")}.pdf`).catch((e) => setActionError(e.message))}>
            Download PDF
          </button>
          {inv.status !== "cancelled" && balance > 0 && <button className="btn btn-primary" onClick={() => setPaying(true)}>Record payment</button>}
          {isAdmin && inv.status !== "cancelled" && (
            <button
              className="btn btn-danger"
              onClick={() => window.confirm("Cancel this bill? Stock will be returned. This cannot be undone.") && act(() => api.post(`/invoices/${inv.id}/cancel`))}
            >
              Cancel bill
            </button>
          )}
        </div>
      </div>
      <Alert>{actionError}</Alert>
      {inv.status !== "cancelled" && <SendBill key={`${inv.id}-${inv.amount_paid}`} invoice={inv} company={company} />}

      <article className="card invoice-doc">
        {inv.status === "cancelled" && <div className="watermark">CANCELLED</div>}
        <header className="inv-head">
          <div>
            <h2 className="inv-company">{company.name}</h2>
            <p className="pre">{company.address}</p>
            <p>GSTIN: <strong>{company.gstin || "—"}</strong> · {company.state} ({company.state_code})</p>
            {company.phone && <p>Ph: {company.phone}</p>}
          </div>
          <div className="inv-meta">
            <h3>TAX INVOICE</h3>
            <p>No: <strong>{inv.invoice_no}</strong></p>
            <p>Date: {date(inv.invoice_date)}</p>
            <p>{igst ? "Inter-state (IGST)" : "Intra-state (CGST + SGST)"}</p>
          </div>
        </header>
        <section className="inv-party">
          <span className="muted">Billed to</span>
          <strong>{inv.customer.name}</strong>
          {inv.customer.address && <span className="pre">{inv.customer.address}</span>}
          <span>GSTIN: {inv.customer.gstin || "Unregistered"}{inv.customer.state && ` · ${inv.customer.state} (${inv.customer.state_code})`}</span>
          {inv.customer.phone && <span>Ph: {inv.customer.phone}</span>}
        </section>
        <div className="table-wrap">
          <table className="inv-table">
            <thead>
              <tr>
                <th>#</th><th>Description</th><th>HSN</th><th className="num">Qty</th><th className="num">Rate</th><th className="num">Disc%</th>
                <th className="num">Taxable</th><th className="num">GST%</th>
                {igst ? <th className="num">IGST</th> : <><th className="num">CGST</th><th className="num">SGST</th></>}
                <th className="num">Total</th>
              </tr>
            </thead>
            <tbody>
              {inv.items.map((it, n) => (
                <tr key={it.id}>
                  <td>{n + 1}</td><td>{it.description}</td><td>{it.hsn_code}</td>
                  <td className="num">{qty(it.qty)} {it.unit}</td><td className="num">{money(it.rate)}</td><td className="num">{it.discount_pct}</td>
                  <td className="num">{money(it.taxable_value)}</td><td className="num">{it.gst_rate}</td>
                  {igst ? <td className="num">{money(it.igst)}</td> : <><td className="num">{money(it.cgst)}</td><td className="num">{money(it.sgst)}</td></>}
                  <td className="num">{money(it.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="inv-foot">
          <div className="inv-words">
            <p><span className="muted">Amount in words</span><br /><strong>{inv.amount_in_words}</strong></p>
            {company.bank_account && <p className="muted">Bank: {company.bank_name} · A/c {company.bank_account} · IFSC {company.bank_ifsc}</p>}
            {inv.notes && <p>Notes: {inv.notes}</p>}
            {company.terms && <p className="muted small">Terms: {company.terms}</p>}
          </div>
          <div className="totals">
            <div className="total-row"><span>Sub total</span><span>{money(inv.subtotal)}</span></div>
            <div className="total-row"><span>Discount</span><span>-{money(inv.discount_total)}</span></div>
            <div className="total-row"><span>Taxable value</span><span>{money(inv.taxable_total)}</span></div>
            {igst ? <div className="total-row"><span>IGST</span><span>{money(inv.igst_total)}</span></div> : (
              <>
                <div className="total-row"><span>CGST</span><span>{money(inv.cgst_total)}</span></div>
                <div className="total-row"><span>SGST</span><span>{money(inv.sgst_total)}</span></div>
              </>
            )}
            <div className="total-row"><span>Round off</span><span>{money(inv.round_off)}</span></div>
            <div className="total-grand"><span>Grand total</span><span>{money(inv.grand_total)}</span></div>
            <div className="total-row"><span>Paid</span><span>{money(inv.amount_paid)}</span></div>
            <div className="total-row strong"><span>Balance due</span><span>{money(balance)}</span></div>
          </div>
        </div>
        <p className="signature">For {company.name}<br /><br />Authorised Signatory</p>
      </article>

      <section className="card no-print">
        <h2>Payments</h2>
        {inv.payments.length === 0 ? <p className="muted">No payments recorded.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Mode</th><th>Reference</th><th className="num">Amount</th>{isAdmin && <th />}</tr></thead>
              <tbody>
                {inv.payments.map((p) => (
                  <tr key={p.id}>
                    <td>{date(p.payment_date)}</td><td className="cap">{p.mode}</td><td>{p.reference}</td><td className="num">{money(p.amount)}</td>
                    {isAdmin && (
                      <td className="num">
                        <button className="btn btn-link" onClick={() => window.confirm("Delete this payment?") && act(() => api.del(`/invoices/${inv.id}/payments/${p.id}`))}>Delete</button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {paying && (
        <PaymentModal
          balance={balance}
          onClose={() => setPaying(false)}
          onSubmit={async (body) => {
            const next = await api.post(`/invoices/${inv.id}/payments`, body);
            setInv(next);
            setPaying(false);
          }}
        />
      )}
    </>
  );
}

function PaymentModal({ balance, onClose, onSubmit }) {
  const [amount, setAmount] = useState(String(balance));
  const [mode, setMode] = useState("cash");
  const [reference, setReference] = useState("");
  const [paymentDate, setPaymentDate] = useState(today());
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onSubmit({ amount: String(amount), mode, reference, payment_date: paymentDate });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Modal title="Record payment" onClose={onClose}>
      <form onSubmit={submit} className="form-grid">
        <Alert>{error}</Alert>
        <Field label={`Amount ₹ (balance ${money(balance)})`}>
          <input type="number" min="0.01" max={balance} step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required autoFocus />
        </Field>
        <Field label="Date"><input type="date" value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} max={today()} required /></Field>
        <Field label="Mode">
          <select value={mode} onChange={(e) => setMode(e.target.value)}>{PAYMENT_MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </Field>
        <Field label="Reference" hint="UPI ref / cheque no."><input value={reference} onChange={(e) => setReference(e.target.value)} maxLength={100} /></Field>
        <div className="form-actions span-2">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save payment"}</button>
        </div>
      </form>
    </Modal>
  );
}
