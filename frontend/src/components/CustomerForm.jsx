import { useState } from "react";
import { api } from "../api";
import { GSTIN_PATTERN, STATES, stateName } from "../constants";
import { Alert, Field } from "./ui";

const EMPTY = { name: "", gstin: "", phone: "", email: "", address: "", state: "", state_code: "" };

export default function CustomerForm({ customer, defaultStateCode, onSaved, onCancel }) {
  const [form, setForm] = useState(() => ({
    ...EMPTY,
    state_code: defaultStateCode ?? "",
    state: stateName(defaultStateCode ?? ""),
    ...(customer ? Object.fromEntries(Object.entries(customer).map(([k, v]) => [k, v ?? ""])) : {}),
  }));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  function setGstin(e) {
    const gstin = e.target.value.toUpperCase();
    // The first two digits of a GSTIN are the state code.
    const code = /^[0-9]{2}/.test(gstin) ? gstin.slice(0, 2) : null;
    setForm((f) => ({ ...f, gstin, ...(code && stateName(code) ? { state_code: code, state: stateName(code) } : {}) }));
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = { ...form, gstin: form.gstin || null, state_code: form.state_code || null };
    delete body.id;
    delete body.created_at;
    try {
      const saved = customer ? await api.put(`/customers/${customer.id}`, body) : await api.post("/customers", body);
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
      <Field label="Name *" span={2}><input value={form.name} onChange={set("name")} required maxLength={150} autoFocus /></Field>
      <Field label="Phone"><input value={form.phone} onChange={set("phone")} maxLength={20} inputMode="tel" /></Field>
      <Field label="Email"><input type="email" value={form.email} onChange={set("email")} maxLength={120} /></Field>
      <Field label="GSTIN" hint="Leave blank for unregistered buyers">
        <input value={form.gstin} onChange={setGstin} pattern={GSTIN_PATTERN} maxLength={15} placeholder="33ABCDE1234F1Z5" />
      </Field>
      <Field label="State" hint="Decides CGST+SGST or IGST">
        <select
          value={form.state_code}
          onChange={(e) => setForm((f) => ({ ...f, state_code: e.target.value, state: stateName(e.target.value) }))}
        >
          <option value="">— Same as shop —</option>
          {STATES.map(([c, n]) => <option key={c} value={c}>{c} · {n}</option>)}
        </select>
      </Field>
      <Field label="Address" span={2}><textarea rows={2} value={form.address} onChange={set("address")} maxLength={500} /></Field>
      <div className="form-actions span-2">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button>
        <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save customer"}</button>
      </div>
    </form>
  );
}
