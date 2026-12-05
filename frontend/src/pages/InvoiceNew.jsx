import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import CustomerForm from "../components/CustomerForm";
import Picker from "../components/Picker";
import { Alert, Field, Modal, PageHead } from "../components/ui";
import { PAYMENT_MODES } from "../constants";
import { invoiceTotals, lineAmounts, money, qty as fmtQty, today } from "../format";
import { useLoader } from "../hooks";

let rowKey = 0;
const newRow = () => ({ key: ++rowKey, product_id: null, qty: "1", rate: "", discount_pct: "0" });

export default function InvoiceNew() {
  const navigate = useNavigate();
  const { data: refs, setData: setRefs, error: loadError } = useLoader(
    () =>
      Promise.all([api.get("/customers", { limit: 500 }), api.get("/products", { limit: 500 }), api.get("/company")]).then(
        ([c, p, company]) => ({ customers: c.items, products: p.items, company }),
      ),
    [],
  );

  const [customerId, setCustomerId] = useState(null);
  const [invoiceDate, setInvoiceDate] = useState(today());
  const [rows, setRows] = useState(() => [newRow()]);
  const [notes, setNotes] = useState("");
  const [paid, setPaid] = useState("");
  const [mode, setMode] = useState("cash");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [addingCustomer, setAddingCustomer] = useState(false);
  const { data: numbering } = useLoader(() => api.get("/numbering", { invoice_date: invoiceDate }), [invoiceDate]);

  const productsById = useMemo(() => new Map((refs?.products ?? []).map((p) => [p.id, p])), [refs]);
  const customer = refs?.customers.find((c) => c.id === customerId);
  const interstate = Boolean(customer?.state_code && refs?.company.state_code && customer.state_code !== refs.company.state_code);

  const computed = rows.map((r) => {
    const p = productsById.get(r.product_id);
    return p ? lineAmounts({ ...r, rate: r.rate === "" ? p.rate : r.rate, gst_rate: p.gst_rate }, interstate) : null;
  });
  const totals = invoiceTotals(computed.filter(Boolean));

  const updateRow = (key, patch) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  const removeRow = (key) => setRows((rs) => (rs.length > 1 ? rs.filter((r) => r.key !== key) : rs));

  function pickProduct(key, id) {
    const p = productsById.get(id);
    updateRow(key, { product_id: id, rate: p ? String(p.rate) : "" });
    // Keep a blank row at the bottom so billing many items is quick.
    setRows((rs) => (rs[rs.length - 1].product_id ? [...rs, newRow()] : rs));
  }

  async function save() {
    setError("");
    const items = rows.filter((r) => r.product_id);
    if (!customerId) return setError("Choose a customer.");
    if (items.length === 0) return setError("Add at least one item.");
    setBusy(true);
    try {
      const inv = await api.post("/invoices", {
        customer_id: customerId,
        invoice_date: invoiceDate,
        notes,
        amount_paid: String(Number(paid) || 0),
        payment_mode: mode,
        items: items.map((r) => ({
          product_id: r.product_id,
          qty: String(r.qty),
          rate: r.rate === "" ? null : String(r.rate),
          discount_pct: String(r.discount_pct || 0),
        })),
      });
      navigate(`/invoices/${inv.id}`, { replace: true });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  if (loadError) return <Alert>{loadError}</Alert>;
  if (!refs) return <p className="muted">Loading…</p>;

  const customerOptions = refs.customers.map((c) => ({ id: c.id, label: c.name, sub: [c.phone, c.gstin].filter(Boolean).join(" · ") }));
  const productOptions = refs.products.map((p) => ({
    id: p.id,
    label: p.name,
    sub: `${money(p.rate)}/${p.unit} · GST ${p.gst_rate}% · stock ${fmtQty(p.stock_qty)}`,
  }));

  return (
    <>
      <PageHead title="New Bill">
        {numbering && <span className="next-no">Bill no. <strong className="mono">{numbering.selected.next_invoice_no}</strong></span>}
      </PageHead>
      <Alert>{error}</Alert>

      <div className="card form-grid cols-3">
        <Field label="Customer *">
          <div className="inline">
            <Picker options={customerOptions} value={customerId} onChange={setCustomerId} placeholder="Search customer…" ariaLabel="Customer" />
            <button type="button" className="btn btn-ghost" onClick={() => setAddingCustomer(true)}>+ New</button>
          </div>
        </Field>
        <Field label="Bill date">
          <input type="date" value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} max={today()} />
        </Field>
        <Field label="Tax type">
          <div className="tax-type">{customer ? (interstate ? "Inter-state · IGST" : "Intra-state · CGST + SGST") : "Choose a customer"}</div>
        </Field>
      </div>

      <div className="card">
        <div className="table-wrap">
          <table className="bill-table">
            <thead>
              <tr>
                <th style={{ width: "34%" }}>Item</th><th className="num">Qty</th><th className="num">Rate ₹</th>
                <th className="num">Disc %</th><th className="num">Taxable</th><th className="num">GST</th><th className="num">Total</th><th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => {
                const p = productsById.get(r.product_id);
                const a = computed[i];
                return (
                  <tr key={r.key}>
                    <td><Picker options={productOptions} value={r.product_id} onChange={(id) => pickProduct(r.key, id)} placeholder="Search product…" ariaLabel={`Item ${i + 1}`} /></td>
                    <td className="num">
                      <div className="qty-cell">
                        <input type="number" min="0.001" step="0.001" value={r.qty} onChange={(e) => updateRow(r.key, { qty: e.target.value })} aria-label="Quantity" />
                        <span className="unit">{p?.unit}</span>
                      </div>
                    </td>
                    <td className="num"><input type="number" min="0" step="0.01" value={r.rate} placeholder={p ? String(p.rate) : ""} onChange={(e) => updateRow(r.key, { rate: e.target.value })} aria-label="Rate" /></td>
                    <td className="num"><input type="number" min="0" max="100" step="0.01" value={r.discount_pct} onChange={(e) => updateRow(r.key, { discount_pct: e.target.value })} aria-label="Discount percent" /></td>
                    <td className="num">{a ? money(a.taxable) : "—"}</td>
                    <td className="num">{a ? <>{money(a.cgst + a.sgst + a.igst)}<small className="muted"> @{p.gst_rate}%</small></> : "—"}</td>
                    <td className="num"><strong>{a ? money(a.total) : "—"}</strong></td>
                    <td><button type="button" className="icon-btn" onClick={() => removeRow(r.key)} aria-label="Remove item" disabled={rows.length === 1}>×</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <button type="button" className="btn btn-ghost" onClick={() => setRows((rs) => [...rs, newRow()])}>+ Add item</button>
      </div>

      <div className="grid-2">
        <div className="card form-grid">
          <Field label="Amount received now ₹">
            <input type="number" min="0" step="0.01" value={paid} onChange={(e) => setPaid(e.target.value)} placeholder="0" />
          </Field>
          <Field label="Payment mode">
            <select value={mode} onChange={(e) => setMode(e.target.value)}>{PAYMENT_MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          </Field>
          <div className="span-2 inline">
            <button type="button" className="btn btn-ghost" onClick={() => setPaid(String(totals.grand))} disabled={!totals.grand}>Paid in full</button>
          </div>
          <Field label="Notes" span={2}><textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} /></Field>
        </div>
        <div className="card totals">
          <Row label="Sub total" value={totals.subtotal} />
          <Row label="Discount" value={-totals.discount} />
          <Row label="Taxable value" value={totals.taxable} />
          {interstate ? <Row label="IGST" value={totals.igst} /> : <><Row label="CGST" value={totals.cgst} /><Row label="SGST" value={totals.sgst} /></>}
          <Row label="Round off" value={totals.roundOff} />
          <div className="total-grand"><span>Grand total</span><span>{money(totals.grand)}</span></div>
          {Number(paid) > 0 && <Row label="Balance due" value={totals.grand - Number(paid)} />}
          <button className="btn btn-primary btn-block btn-lg" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save bill"}</button>
        </div>
      </div>

      {addingCustomer && (
        <Modal title="New customer" onClose={() => setAddingCustomer(false)}>
          <CustomerForm
            defaultStateCode={refs.company.state_code}
            onCancel={() => setAddingCustomer(false)}
            onSaved={(c) => {
              setRefs((r) => ({ ...r, customers: [...r.customers, c].sort((a, b) => a.name.localeCompare(b.name)) }));
              setCustomerId(c.id);
              setAddingCustomer(false);
            }}
          />
        </Modal>
      )}
    </>
  );
}

function Row({ label, value }) {
  return <div className="total-row"><span>{label}</span><span>{money(value)}</span></div>;
}
