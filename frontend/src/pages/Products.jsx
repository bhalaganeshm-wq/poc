import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import ProductForm from "../components/ProductForm";
import { Alert, Empty, Modal, PageHead, Pager } from "../components/ui";
import { money, qty } from "../format";
import { useDebounced, useLoader } from "../hooks";

const LIMIT = 25;

export default function Products() {
  const { isAdmin } = useAuth();
  const [q, setQ] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(null);
  const [actionError, setActionError] = useState("");
  const dq = useDebounced(q);
  const { data, error, reload } = useLoader(
    () => api.get("/products", { q: dq, low_stock: lowOnly || undefined, limit: LIMIT, offset }),
    [dq, lowOnly, offset],
  );

  async function remove(p) {
    if (!window.confirm(`Delete ${p.name}?`)) return;
    setActionError("");
    try {
      await api.del(`/products/${p.id}`);
      reload();
    } catch (e) {
      setActionError(e.message);
    }
  }

  return (
    <>
      <PageHead title="Products & Stock">
        <button className="btn btn-primary" onClick={() => setEditing("new")}>+ Add product</button>
      </PageHead>
      <div className="card filters">
        <input placeholder="Search name, category or HSN" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} maxLength={100} />
        <label className="check">
          <input type="checkbox" checked={lowOnly} onChange={(e) => { setLowOnly(e.target.checked); setOffset(0); }} /> Low stock only
        </label>
      </div>
      <Alert>{error || actionError}</Alert>
      <div className="card">
        {data?.items.length === 0 ? <Empty>No products found.</Empty> : data && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Product</th><th>Category</th><th>HSN</th><th className="num">Rate</th><th className="num">GST</th><th className="num">Stock</th><th /></tr>
              </thead>
              <tbody>
                {data.items.map((p) => {
                  const low = p.stock_qty <= p.low_stock_alert;
                  return (
                    <tr key={p.id}>
                      <td><strong>{p.name}</strong></td>
                      <td>{p.category}</td>
                      <td className="mono">{p.hsn_code}</td>
                      <td className="num">{money(p.rate)}/{p.unit}</td>
                      <td className="num">{p.gst_rate}%</td>
                      <td className={`num ${p.stock_qty <= 0 ? "text-danger" : low ? "text-warn" : ""}`}>{qty(p.stock_qty)} {p.unit}</td>
                      <td className="num row-actions">
                        <button className="btn btn-link" onClick={() => setEditing(p)}>Edit</button>
                        {isAdmin && <button className="btn btn-link text-danger" onClick={() => remove(p)}>Delete</button>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pager total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />}
      </div>
      {editing && (
        <Modal title={editing === "new" ? "New product" : `Edit ${editing.name}`} onClose={() => setEditing(null)}>
          <ProductForm
            product={editing === "new" ? null : editing}
            onCancel={() => setEditing(null)}
            onSaved={() => { setEditing(null); reload(); }}
          />
        </Modal>
      )}
    </>
  );
}
