import { useState } from "react";
import { api } from "../api";
import { useLoader } from "../hooks";
import { Alert, Field } from "./ui";

// Admin-only: save the GSTIN lookup key. The server never sends the key back, only its last 4 characters.
export default function GstinKeySettings() {
  const { data, setData, error } = useLoader(() => api.get("/settings/gstin-key"), []);
  const [key, setKey] = useState("");
  const [msg, setMsg] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);

  async function run(action, success) {
    setBusy(true);
    setMsg({ kind: "", text: "" });
    try {
      setData(await action());
      setKey("");
      setMsg({ kind: "success", text: success });
    } catch (e) {
      setMsg({ kind: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  }

  const save = (e) => {
    e.preventDefault();
    run(() => api.put("/settings/gstin-key", { api_key: key.trim() }), "Key saved. Fetch details in the customer form will now look up GSTINs.");
  };

  return (
    <form className="card" onSubmit={save}>
      <h2>GSTIN lookup <span className="muted small">fills customer name and address from a GSTIN</span></h2>
      <p className="muted">
        Get a key at <a href="https://gstincheck.co.in" target="_blank" rel="noopener noreferrer">gstincheck.co.in</a>.
        The free trial gives 20 lookups. Each lookup uses one credit, and a repeat lookup of the same GSTIN uses none.
      </p>
      <Alert kind={msg.kind || "error"}>{error || msg.text}</Alert>
      {data && (
        <p>
          Status:{" "}
          {data.configured ? (
            <strong className="text-ok">On · key {data.hint}{data.source === "environment" ? " (from server settings)" : ""}</strong>
          ) : (
            <strong className="text-warn">Off · no key saved</strong>
          )}
        </p>
      )}
      <div className="form-grid">
        <Field label={data?.configured ? "Replace key" : "API key"} span={2}>
          <div className="inline">
            <input type="password" autoComplete="off" spellCheck={false} value={key} onChange={(e) => setKey(e.target.value)}
                   placeholder="Paste your key here" maxLength={200} required />
            <button className="btn btn-primary" disabled={busy || key.trim().length < 4}>Save key</button>
          </div>
        </Field>
      </div>
      {data?.source === "settings" && (
        <button type="button" className="btn btn-link text-danger" disabled={busy}
                onClick={() => window.confirm("Remove the saved key? GSTIN lookup will stop working.") && run(() => api.del("/settings/gstin-key"), "Key removed.")}>
          Remove key
        </button>
      )}
    </form>
  );
}
