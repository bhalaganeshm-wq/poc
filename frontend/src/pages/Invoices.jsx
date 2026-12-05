import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Alert, Empty, PageHead, Pager, StatusBadge } from "../components/ui";
import { date, money } from "../format";
import { useDebounced, useLoader } from "../hooks";

const LIMIT = 25;

export default function Invoices() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [fy, setFy] = useState("");
  const { data: numbering } = useLoader(() => api.get("/numbering"), []);
  const [offset, setOffset] = useState(0);
  const dq = useDebounced(q);
  const [params, setParams] = useSearchParams();
  const customerId = params.get("customer") || "";

  const { data, error, loading } = useLoader(
    () => api.get("/invoices", { q: dq, status, customer_id: customerId, fy, date_from: from, date_to: to, limit: LIMIT, offset }),
    [dq, status, customerId, fy, from, to, offset],
  );

  const resetting = (setter) => (e) => {
    setter(e.target.value);
    setOffset(0);
  };

  return (
    <>
      <PageHead title="Invoices">
        <Link className="btn btn-primary" to="/invoices/new">+ New Bill</Link>
      </PageHead>
      <div className="card filters">
        <input placeholder="Search invoice no. or customer" value={q} onChange={resetting(setQ)} maxLength={100} />
        <select value={status} onChange={resetting(setStatus)} aria-label="Status">
          <option value="">All statuses</option>
          <option value="unpaid">Unpaid</option>
          <option value="partial">Partial</option>
          <option value="paid">Paid</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <select value={fy} onChange={resetting(setFy)} aria-label="Financial year">
          <option value="">All years</option>
          {numbering?.years.filter((y) => y.bill_count > 0).map((y) => (
            <option key={y.financial_year} value={y.financial_year}>FY {y.financial_year}</option>
          ))}
        </select>
        <input type="date" value={from} onChange={resetting(setFrom)} aria-label="From date" />
        <input type="date" value={to} onChange={resetting(setTo)} aria-label="To date" />
        {customerId && <button className="btn btn-ghost" onClick={() => setParams({})}>× One customer only</button>}
      </div>
      <Alert>{error}</Alert>
      <div className="card">
        {loading && !data ? <p className="muted">Loading…</p> : data?.items.length === 0 ? (
          <Empty>No invoices match.</Empty>
        ) : data && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Invoice</th><th>Date</th><th>Customer</th><th className="num">Total</th><th className="num">Balance</th><th>Status</th></tr>
              </thead>
              <tbody>
                {data.items.map((i) => (
                  <tr key={i.id}>
                    <td><Link to={`/invoices/${i.id}`}>{i.invoice_no}</Link></td>
                    <td>{date(i.invoice_date)}</td>
                    <td>{i.customer_name}</td>
                    <td className="num">{money(i.grand_total)}</td>
                    <td className="num">{i.status === "cancelled" ? "—" : money(i.grand_total - i.amount_paid)}</td>
                    <td><StatusBadge status={i.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pager total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />}
      </div>
    </>
  );
}
