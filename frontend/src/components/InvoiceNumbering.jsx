import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { useLoader } from "../hooks";
import { Alert } from "./ui";

// Shows each financial year's bill numbers and lets an admin set the next number.
export default function InvoiceNumbering() {
  const { isAdmin } = useAuth();
  const { data, error, reload } = useLoader(() => api.get("/numbering"), []);
  const [editing, setEditing] = useState(null); // financial year being edited
  const [value, setValue] = useState("");
  const [msg, setMsg] = useState({ kind: "", text: "" });

  async function save(fy) {
    setMsg({ kind: "", text: "" });
    try {
      const r = await api.put("/numbering", { financial_year: fy, next_seq: Number(value) });
      setMsg({ kind: "success", text: `Next bill in ${fy} will be ${r.next_invoice_no}.` });
      setEditing(null);
      reload();
    } catch (e) {
      setMsg({ kind: "error", text: e.message });
    }
  }

  return (
    <section className="card">
      <h2>Invoice numbering</h2>
      <p className="muted">
        Bills are numbered <span className="mono">PREFIX/YEAR/0001</span>. Numbering restarts at 0001 on 1 April by itself:
        a bill dated in the new financial year gets the new year in its number, and older bills keep theirs.
        Change the prefix in <em>Shop details</em> above. It applies to new bills only.
      </p>
      <Alert kind={msg.kind || "error"}>{error || msg.text}</Alert>
      {data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Financial year</th><th className="num">Bills</th><th>Last bill no.</th><th>Next bill no.</th>{isAdmin && <th />}</tr>
            </thead>
            <tbody>
              {data.years.map((y) => (
                <tr key={y.financial_year}>
                  <td>
                    <strong>{y.financial_year}</strong>
                    {y.financial_year === data.current_financial_year && <span className="badge badge-paid tag">current</span>}
                  </td>
                  <td className="num">{y.bill_count}</td>
                  <td className="mono">{y.last_invoice_no || <span className="muted">—</span>}</td>
                  <td className="mono">
                    {editing === y.financial_year ? (
                      <span className="inline seq-edit">
                        <span>{data.prefix}/{y.financial_year}/</span>
                        <input type="number" min={(y.last_invoice_no ? y.next_seq : 1)} max={999999} value={value}
                               onChange={(e) => setValue(e.target.value)} aria-label="Next number" autoFocus />
                      </span>
                    ) : y.next_invoice_no}
                  </td>
                  {isAdmin && (
                    <td className="num row-actions">
                      {editing === y.financial_year ? (
                        <>
                          <button className="btn btn-link" onClick={() => save(y.financial_year)} disabled={!value}>Save</button>
                          <button className="btn btn-link" onClick={() => setEditing(null)}>Cancel</button>
                        </>
                      ) : (
                        <button className="btn btn-link" onClick={() => { setEditing(y.financial_year); setValue(String(y.next_seq)); setMsg({ kind: "", text: "" }); }}>
                          Change next no.
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">
        You can move numbering forward, for example to continue from your old software. It can't go back to a number
        already used, because GST requires every bill number in a year to be unique.
      </p>
    </section>
  );
}
