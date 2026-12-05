import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import CustomerForm from "../components/CustomerForm";
import { Alert, Empty, Modal, PageHead, Pager } from "../components/ui";
import { useDebounced, useLoader } from "../hooks";

const LIMIT = 25;

export default function Customers() {
  const { isAdmin } = useAuth();
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(null); // null | "new" | customer
  const [actionError, setActionError] = useState("");
  const dq = useDebounced(q);
  const { data, error, reload } = useLoader(() => api.get("/customers", { q: dq, limit: LIMIT, offset }), [dq, offset]);
  const { data: company } = useLoader(() => api.get("/company"), []);

  async function remove(c) {
    if (!window.confirm(`Delete ${c.name}?`)) return;
    setActionError("");
    try {
      await api.del(`/customers/${c.id}`);
      reload();
    } catch (e) {
      setActionError(e.message);
    }
  }

  return (
    <>
      <PageHead title="Customers">
        <button className="btn btn-primary" onClick={() => setEditing("new")}>+ Add customer</button>
      </PageHead>
      <div className="card filters">
        <input placeholder="Search name, phone or GSTIN" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} maxLength={100} />
      </div>
      <Alert>{error || actionError}</Alert>
      <div className="card">
        {data?.items.length === 0 ? <Empty>No customers yet.</Empty> : data && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Phone</th><th>GSTIN</th><th>State</th><th /></tr></thead>
              <tbody>
                {data.items.map((c) => (
                  <tr key={c.id}>
                    <td><strong>{c.name}</strong></td>
                    <td>{c.phone}</td>
                    <td className="mono">{c.gstin || <span className="muted">Unregistered</span>}</td>
                    <td>{c.state}</td>
                    <td className="num row-actions">
                      <Link className="btn btn-link" to={`/invoices?customer=${c.id}`}>Bills</Link>
                      <button className="btn btn-link" onClick={() => setEditing(c)}>Edit</button>
                      {isAdmin && <button className="btn btn-link text-danger" onClick={() => remove(c)}>Delete</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pager total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />}
      </div>
      {editing && (
        <Modal title={editing === "new" ? "New customer" : `Edit ${editing.name}`} onClose={() => setEditing(null)}>
          <CustomerForm
            customer={editing === "new" ? null : editing}
            defaultStateCode={company?.state_code}
            onCancel={() => setEditing(null)}
            onSaved={() => { setEditing(null); reload(); }}
          />
        </Modal>
      )}
    </>
  );
}
