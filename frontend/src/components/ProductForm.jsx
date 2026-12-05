import { useState } from "react";
import { api } from "../api";
import { CATEGORIES, GST_RATES, UNITS } from "../constants";
import { Alert, Field } from "./ui";

const EMPTY = { name: "", category: "", hsn_code: "", unit: "m", rate: "", gst_rate: 5, stock_qty: 0, low_stock_alert: 0 };

export default function ProductForm({ product, onSaved, onCancel }) {
  const [form, setForm] = useState(() => ({ ...EMPTY, ...(product ?? {}) }));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = {
      name: form.name,
      category: form.category,
      hsn_code: form.hsn_code,
      unit: form.unit,
      rate: String(form.rate || 0),
      gst_rate: String(form.gst_rate),
      stock_qty: String(form.stock_qty || 0),
      low_stock_alert: String(form.low_stock_alert || 0),
    };
    try {
      const saved = product ? await api.put(`/products/${product.id}`, body) : await api.post("/products", body);
      onSaved(saved);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="form-grid">
      <Alert>{error}</Alert>
      <Field label="Product name *" span={2}>
        <input value={form.name} onChange={set("name")} required maxLength={150} autoFocus placeholder="e.g. Kanchipuram Silk Saree" />
      </Field>
      <Field label="Category">
        <input list="categories" value={form.category} onChange={set("category")} maxLength={60} />
        <datalist id="categories">{CATEGORIES.map((c) => <option key={c} value={c} />)}</datalist>
      </Field>
      <Field label="HSN code" hint="4–8 digits, e.g. 5208 cotton, 5007 silk">
        <input value={form.hsn_code} onChange={set("hsn_code")} pattern="[0-9]{4,8}" maxLength={8} inputMode="numeric" />
      </Field>
      <Field label="Unit">
        <select value={form.unit} onChange={set("unit")}>{UNITS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
      </Field>
      <Field label="Rate (₹ per unit) *">
        <input type="number" min="0" step="0.01" value={form.rate} onChange={set("rate")} required />
      </Field>
      <Field label="GST %">
        <select value={form.gst_rate} onChange={set("gst_rate")}>{GST_RATES.map((r) => <option key={r} value={r}>{r}%</option>)}</select>
      </Field>
      <Field label="Stock in hand">
        <input type="number" step="0.001" value={form.stock_qty} onChange={set("stock_qty")} />
      </Field>
      <Field label="Low stock alert at">
        <input type="number" min="0" step="0.001" value={form.low_stock_alert} onChange={set("low_stock_alert")} />
      </Field>
      <div className="form-actions span-2">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button>
        <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save product"}</button>
      </div>
    </form>
  );
}
