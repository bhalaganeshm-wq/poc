import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import GstinKeySettings from "../components/GstinKeySettings";
import InvoiceNumbering from "../components/InvoiceNumbering";
import SmsGatewaySettings from "../components/SmsGatewaySettings";
import { Alert, Field, PageHead } from "../components/ui";
import { GSTIN_PATTERN, STATES, stateName } from "../constants";
import { useLoader } from "../hooks";

export default function Settings() {
  const { isAdmin } = useAuth();
  return (
    <>
      <PageHead title="Settings" />
      <CompanySettings />
      <InvoiceNumbering />
      {isAdmin && <GstinKeySettings />}
      {isAdmin && <SmsGatewaySettings />}
      <ChangePassword />
    </>
  );
}

function CompanySettings() {
  const { isAdmin } = useAuth();
  const { data, error } = useLoader(() => api.get("/company"), []);
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (data) setForm(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v ?? ""])));
  }, [data]);

  if (error) return <Alert>{error}</Alert>;
  if (!form) return <p className="muted">Loading…</p>;
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setMsg({ kind: "", text: "" });
    const body = { ...form, gstin: form.gstin || null };
    delete body.id;
    try {
      const saved = await api.put("/company", body);
      setForm(Object.fromEntries(Object.entries(saved).map(([k, v]) => [k, v ?? ""])));
      setMsg({ kind: "success", text: "Shop details saved." });
    } catch (err) {
      setMsg({ kind: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Shop details <span className="muted small">printed on every bill</span></h2>
      {!isAdmin && <p className="muted">Only an admin can change these.</p>}
      <Alert kind={msg.kind || "error"}>{msg.text}</Alert>
      <fieldset disabled={!isAdmin} className="form-grid">
        <Field label="Shop name *" span={2}><input value={form.name} onChange={set("name")} required maxLength={150} /></Field>
        <Field label="Address" span={2}><textarea rows={2} value={form.address} onChange={set("address")} maxLength={500} /></Field>
        <Field label="GSTIN"><input value={form.gstin} onChange={(e) => setForm((f) => ({ ...f, gstin: e.target.value.toUpperCase() }))} pattern={GSTIN_PATTERN} maxLength={15} /></Field>
        <Field label="State *">
          <select value={form.state_code} onChange={(e) => setForm((f) => ({ ...f, state_code: e.target.value, state: stateName(e.target.value) }))} required>
            {STATES.map(([c, n]) => <option key={c} value={c}>{c} · {n}</option>)}
          </select>
        </Field>
        <Field label="Phone"><input value={form.phone} onChange={set("phone")} maxLength={20} /></Field>
        <Field label="Email"><input type="email" value={form.email} onChange={set("email")} maxLength={120} /></Field>
        <Field label="Bank name"><input value={form.bank_name} onChange={set("bank_name")} maxLength={100} /></Field>
        <Field label="Account number"><input value={form.bank_account} onChange={set("bank_account")} maxLength={30} /></Field>
        <Field label="IFSC"><input value={form.bank_ifsc} onChange={(e) => setForm((f) => ({ ...f, bank_ifsc: e.target.value.toUpperCase() }))} maxLength={11} /></Field>
        <Field label="Invoice prefix" hint="e.g. SLT → SLT/2026-27/0001">
          <input value={form.invoice_prefix} onChange={set("invoice_prefix")} pattern="[A-Za-z0-9\-]{1,10}" maxLength={10} required />
        </Field>
        <Field label="Terms & conditions" span={2}><textarea rows={2} value={form.terms} onChange={set("terms")} maxLength={1000} /></Field>
        <label className="check span-2">
          <input type="checkbox" checked={Boolean(form.allow_negative_stock)} onChange={(e) => setForm((f) => ({ ...f, allow_negative_stock: e.target.checked }))} />
          Allow billing when stock is not enough
        </label>
        {isAdmin && <div className="form-actions span-2"><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save details"}</button></div>}
      </fieldset>
    </form>
  );
}

function ChangePassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [msg, setMsg] = useState({ kind: "", text: "" });

  async function submit(e) {
    e.preventDefault();
    if (next !== confirm) return setMsg({ kind: "error", text: "New passwords do not match." });
    try {
      await api.post("/auth/change-password", { current_password: current, new_password: next });
      setCurrent(""); setNext(""); setConfirm("");
      setMsg({ kind: "success", text: "Password changed. Other devices have been signed out." });
    } catch (err) {
      setMsg({ kind: "error", text: err.message });
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      <h2 className="span-2">Change my password</h2>
      <Alert kind={msg.kind || "error"}>{msg.text}</Alert>
      <Field label="Current password" span={2}><input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required /></Field>
      <Field label="New password" hint="At least 8 characters"><input type="password" autoComplete="new-password" minLength={8} maxLength={72} value={next} onChange={(e) => setNext(e.target.value)} required /></Field>
      <Field label="Confirm new password"><input type="password" autoComplete="new-password" minLength={8} maxLength={72} value={confirm} onChange={(e) => setConfirm(e.target.value)} required /></Field>
      <div className="form-actions span-2"><button className="btn btn-primary">Change password</button></div>
    </form>
  );
}
