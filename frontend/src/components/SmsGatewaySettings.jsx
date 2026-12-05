import { useState } from "react";
import { api } from "../api";
import { useLoader } from "../hooks";
import { Alert, Field } from "./ui";

const PROVIDERS = {
  textbee: "Android phone (textbee.dev)",
  twilio: "Twilio",
};

// Admin-only: connect an SMS provider so bills can be sent as SMS from the app.
// Secrets are never shown again after saving; leaving a secret blank keeps the saved one.
export default function SmsGatewaySettings() {
  const { data, setData, error } = useLoader(() => api.get("/settings/sms"), []);
  const [form, setForm] = useState(null);
  const [testPhone, setTestPhone] = useState("");
  const [msg, setMsg] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);

  // Start editing from the saved values once they load.
  const f = form ?? (data && {
    provider: data.provider,
    api_key: "",
    device_id: data.textbee.device_id,
    account_sid: data.twilio.account_sid,
    auth_token: "",
    from_number: data.twilio.from_number,
  });
  const set = (k) => (e) => setForm({ ...f, [k]: e.target.value.trim() });

  async function run(action, success) {
    setBusy(true);
    setMsg({ kind: "", text: "" });
    try {
      const r = await action();
      if (r && "configured" in r) {
        setData(r);
        setForm(null);
      }
      setMsg({ kind: "success", text: typeof success === "function" ? success(r) : success });
    } catch (e) {
      setMsg({ kind: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  }

  function save(e) {
    e.preventDefault();
    const body = { ...f, api_key: f.api_key || null, auth_token: f.auth_token || null };
    run(() => api.put("/settings/sms", body), "Saved. Send a test SMS to check it works.");
  }

  if (error) return <section className="card"><Alert>{error}</Alert></section>;
  if (!f) return null;
  const savedHere = data.provider === f.provider && data.configured;

  return (
    <section className="card">
      <h2>SMS gateway <span className="muted small">send bills as SMS straight from the app</span></h2>
      <Alert kind={msg.kind || "error"}>{msg.text}</Alert>
      <p>Status: {data.configured
        ? <strong className="text-ok">On · {PROVIDERS[data.provider]}</strong>
        : <strong className="text-warn">Off · not connected</strong>}
      </p>

      <div className="segmented" role="radiogroup" aria-label="SMS provider">
        {Object.entries(PROVIDERS).map(([value, label]) => (
          <label key={value} className={f.provider === value ? "active" : ""}>
            <input type="radio" name="provider" value={value} checked={f.provider === value} onChange={set("provider")} />
            {label}
          </label>
        ))}
      </div>

      <form className="form-grid" onSubmit={save}>
        {f.provider === "twilio" ? (
          <>
            <ol className="steps muted span-2">
              <li>Sign up at <a href="https://www.twilio.com/try-twilio" target="_blank" rel="noopener noreferrer">twilio.com/try-twilio</a>. The free trial gives you credit and a phone number.</li>
              <li>In the Twilio Console, copy the <em>Account SID</em> and <em>Auth Token</em>, and get a trial phone number.</li>
              <li>Under <em>Messaging → Settings → Geo permissions</em>, tick <strong>India</strong>.</li>
              <li>Trial only: add each customer number you want to text under <em>Phone Numbers → Verified Caller IDs</em>.</li>
            </ol>
            <Field label="Account SID *"><input value={f.account_sid} onChange={set("account_sid")} placeholder="AC…" maxLength={34} spellCheck={false} required /></Field>
            <Field label={data.twilio.token_hint ? `Auth Token (saved ${data.twilio.token_hint}, blank keeps it)` : "Auth Token *"}>
              <input type="password" autoComplete="off" value={f.auth_token} onChange={set("auth_token")} maxLength={32} spellCheck={false} required={!data.twilio.token_hint} />
            </Field>
            <Field label="From number *" hint="Your Twilio number like +1415…, or a Messaging Service SID (MG…)" span={2}>
              <input value={f.from_number} onChange={set("from_number")} placeholder="+14155550123" maxLength={34} spellCheck={false} required />
            </Field>
            <p className="muted small span-2">
              Trial messages start with &quot;Sent from your Twilio trial account&quot; and can only go to verified numbers. After
              upgrading, each SMS to India is charged by Twilio, and regular business SMS in India needs DLT registration.
            </p>
          </>
        ) : (
          <>
            <ol className="steps muted span-2">
              <li>Create a free account at <a href="https://textbee.dev" target="_blank" rel="noopener noreferrer">textbee.dev</a> and verify your email.</li>
              <li>Install the textbee app on the shop&apos;s Android phone (textbee.dev/download), allow SMS, and connect the phone.</li>
              <li>In the textbee dashboard click <em>Generate API Key</em> and paste it below.</li>
            </ol>
            <Field label={data.textbee.hint ? `API key (saved ${data.textbee.hint}, blank keeps it)` : "API key *"}>
              <input type="password" autoComplete="off" value={f.api_key} onChange={set("api_key")} maxLength={200} spellCheck={false} required={!data.textbee.hint} />
            </Field>
            <Field label="Device ID (optional)" hint="Only if you connect more than one phone">
              <input value={f.device_id} onChange={set("device_id")} maxLength={64} spellCheck={false} />
            </Field>
            <p className="muted small span-2">Free plan: 50 SMS a day, 300 a month. Uses your SIM&apos;s SMS pack, and the phone must stay on with internet.</p>
          </>
        )}
        <div className="form-actions span-2">
          {data.configured && (
            <button type="button" className="btn btn-link text-danger" disabled={busy}
                    onClick={() => window.confirm("Disconnect SMS and delete the saved keys?") && run(() => api.del("/settings/sms"), "SMS disconnected.")}>
              Disconnect
            </button>
          )}
          <button className="btn btn-primary" disabled={busy}>{f.provider === data.provider ? "Save" : `Switch to ${PROVIDERS[f.provider]}`}</button>
        </div>
      </form>

      {savedHere && (
        <form className="inline test-sms" onSubmit={(e) => { e.preventDefault(); run(() => api.post("/settings/sms/test", { phone: testPhone }), (r) => `Test SMS accepted for ${r.to}. It should arrive within a minute.`); }}>
          <input value={testPhone} onChange={(e) => setTestPhone(e.target.value)} placeholder="Your mobile number" inputMode="tel" maxLength={20} required aria-label="Test mobile number" />
          <button className="btn btn-ghost" disabled={busy}>Send test SMS</button>
        </form>
      )}
    </section>
  );
}
