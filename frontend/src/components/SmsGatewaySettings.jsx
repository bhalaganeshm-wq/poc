import { useState } from "react";
import { api } from "../api";
import { useLoader } from "../hooks";
import { Alert, Field } from "./ui";

// Admin-only: connect textbee.dev so bills can be sent as SMS from the shop's own Android phone.
export default function SmsGatewaySettings() {
  const { data, setData, error } = useLoader(() => api.get("/settings/sms"), []);
  const [key, setKey] = useState("");
  const [device, setDevice] = useState(null); // null = not edited yet
  const [testPhone, setTestPhone] = useState("");
  const [msg, setMsg] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);
  const deviceValue = device ?? data?.device_id ?? "";

  async function run(action, success) {
    setBusy(true);
    setMsg({ kind: "", text: "" });
    try {
      const r = await action();
      if (r && "configured" in r) {
        setData(r);
        setDevice(null);
        setKey("");
      }
      setMsg({ kind: "success", text: typeof success === "function" ? success(r) : success });
    } catch (e) {
      setMsg({ kind: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  }

  const save = (e) => {
    e.preventDefault();
    run(() => api.put("/settings/sms", { api_key: key.trim() || null, device_id: deviceValue.trim() }), "SMS gateway saved. Send a test message to check it.");
  };

  return (
    <section className="card">
      <h2>SMS gateway <span className="muted small">send bills as SMS from your own Android phone, free</span></h2>
      <ol className="steps muted">
        <li>Create a free account at <a href="https://textbee.dev" target="_blank" rel="noopener noreferrer">textbee.dev</a> and verify your email.</li>
        <li>Install the textbee app on the shop's Android phone (from textbee.dev/download), allow SMS permission, and connect the phone.</li>
        <li>In the textbee dashboard, click <em>Generate API Key</em>, then paste the key below.</li>
      </ol>
      <p className="muted small">The free plan allows 50 SMS a day and 300 a month. Messages use your SIM's SMS pack, and the phone must stay on with internet.</p>
      <Alert kind={msg.kind || "error"}>{error || msg.text}</Alert>
      {data && (
        <p>Status: {data.configured
          ? <strong className="text-ok">On · key {data.hint}</strong>
          : <strong className="text-warn">Off · not connected</strong>}
        </p>
      )}
      <form className="form-grid" onSubmit={save}>
        <Field label={data?.configured ? "Replace API key (leave blank to keep)" : "API key *"}>
          <input type="password" autoComplete="off" spellCheck={false} value={key} onChange={(e) => setKey(e.target.value)}
                 placeholder="Paste your textbee API key" maxLength={200} required={!data?.configured} />
        </Field>
        <Field label="Device ID (optional)" hint="Only if you connect more than one phone">
          <input value={deviceValue} onChange={(e) => setDevice(e.target.value)} maxLength={64} spellCheck={false} />
        </Field>
        <div className="form-actions span-2">
          {data?.configured && (
            <button type="button" className="btn btn-link text-danger" disabled={busy}
                    onClick={() => window.confirm("Disconnect the SMS gateway?") && run(() => api.del("/settings/sms"), "SMS gateway disconnected.")}>
              Disconnect
            </button>
          )}
          <button className="btn btn-primary" disabled={busy}>Save</button>
        </div>
      </form>
      {data?.configured && (
        <form className="inline test-sms" onSubmit={(e) => { e.preventDefault(); run(() => api.post("/settings/sms/test", { phone: testPhone }), (r) => `Test SMS sent to ${r.to}. It should arrive within a minute.`); }}>
          <input value={testPhone} onChange={(e) => setTestPhone(e.target.value)} placeholder="Your mobile number" inputMode="tel" maxLength={20} required aria-label="Test mobile number" />
          <button className="btn btn-ghost" disabled={busy}>Send test SMS</button>
        </form>
      )}
    </section>
  );
}
