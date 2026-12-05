import { useEffect, useState } from "react";
import { api } from "../api";
import { GSTIN_PATTERN, STATES, isValidGstin, stateName } from "../constants";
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
  const gstin = useGstinCheck(form.gstin, customer?.id);

  function setGstin(e) {
    const value = e.target.value.toUpperCase().replace(/\s/g, "");
    // The first two digits of a GSTIN are the state code.
    const code = /^[0-9]{2}/.test(value) ? value.slice(0, 2) : null;
    setForm((f) => ({ ...f, gstin: value, ...(code && stateName(code) ? { state_code: code, state: stateName(code) } : {}) }));
  }

  async function fetchDetails() {
    const d = await gstin.fetchDetails();
    if (!d) return;
    setForm((f) => ({
      ...f,
      name: d.trade_name || d.legal_name || f.name,
      address: d.address || f.address,
    }));
  }

  async function submit(e) {
    e.preventDefault();
    if (form.gstin && !isValidGstin(form.gstin)) return setError("GSTIN check digit is wrong — please re-check the number.");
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
      <Field label="GSTIN" span={2} hint="Leave blank for unregistered buyers. State is filled from the first two digits.">
        <div className="inline">
          <input value={form.gstin} onChange={setGstin} pattern={GSTIN_PATTERN} maxLength={15} placeholder="33ABCDE1234F1Z7" autoFocus={!customer} />
          <button type="button" className="btn btn-ghost" onClick={fetchDetails} disabled={!gstin.valid || gstin.fetching}>
            {gstin.fetching ? "Fetching…" : "Fetch details"}
          </button>
        </div>
      </Field>
      {gstin.message && <div className={`span-2 gstin-note gstin-${gstin.message.kind}`}>{gstin.message.text}</div>}
      <Field label="Name *" span={2}><input value={form.name} onChange={set("name")} required maxLength={150} /></Field>
      <Field label="Phone"><input value={form.phone} onChange={set("phone")} maxLength={20} inputMode="tel" /></Field>
      <Field label="Email"><input type="email" value={form.email} onChange={set("email")} maxLength={120} /></Field>
      <Field label="State" hint="Decides CGST+SGST or IGST" span={2}>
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

// Checks a GSTIN as it is typed: format and check digit locally, then asks the server
// whether it already belongs to a customer. The paid online lookup only runs on the button.
function useGstinCheck(value, ownId) {
  const [message, setMessage] = useState(null);
  const [fetching, setFetching] = useState(false);
  const complete = value.length === 15;
  const valid = complete && isValidGstin(value);

  useEffect(() => {
    if (!complete) return setMessage(null);
    if (!valid) return setMessage({ kind: "error", text: "This GSTIN is not valid — the check digit does not match. Look for a typo." });
    let live = true;
    api.get(`/gstin/${value}`).then((r) => {
      if (!live) return;
      const dup = r.existing_customer && r.existing_customer.id !== ownId;
      setMessage(
        dup
          ? { kind: "warn", text: `Already saved as customer “${r.existing_customer.name}”.` }
          : { kind: "ok", text: `Valid GSTIN · ${stateName(r.state_code) || r.state_code} · PAN ${r.pan}` },
      );
    }).catch(() => {});
    return () => { live = false; };
  }, [value, complete, valid, ownId]);

  async function fetchDetails() {
    setFetching(true);
    try {
      const r = await api.get(`/gstin/${value}`, { fetch: true });
      if (r.details) {
        const status = r.details.status ? ` · Status: ${r.details.status}` : "";
        setMessage({ kind: "ok", text: `Filled from GST records: ${r.details.legal_name || r.details.trade_name}${status}` });
        return r.details;
      }
      setMessage({ kind: "warn", text: r.lookup_error });
      return null;
    } catch (e) {
      setMessage({ kind: "error", text: e.message });
      return null;
    } finally {
      setFetching(false);
    }
  }

  return { valid, fetching, message, fetchDetails };
}
