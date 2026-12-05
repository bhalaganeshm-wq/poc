import { Link } from "react-router-dom";
import { api } from "../api";
import { Alert, Empty, PageHead, StatusBadge } from "../components/ui";
import { date, money, qty } from "../format";
import { useLoader } from "../hooks";

function Stat({ label, value, note }) {
  return (
    <div className="card stat">
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
      {note && <span className="stat-note">{note}</span>}
    </div>
  );
}

function SalesChart({ days }) {
  const max = Math.max(...days.map((d) => d.total), 1);
  return (
    <div className="chart" role="img" aria-label="Sales for the last 14 days">
      {days.map((d) => (
        <div key={d.date} className="chart-col" title={`${date(d.date)}: ${money(d.total)}`}>
          <div className="chart-bar" style={{ height: `${(d.total / max) * 100}%` }} />
          <span className="chart-label">{d.date.slice(8)}</span>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const { data, error, loading } = useLoader(() => api.get("/dashboard"), []);

  return (
    <>
      <PageHead title="Dashboard">
        <Link className="btn btn-primary" to="/invoices/new">+ New Bill</Link>
      </PageHead>
      <Alert>{error}</Alert>
      {loading && !data && <p className="muted">Loading…</p>}
      {data && (
        <>
          <div className="stats">
            <Stat label="Today's sales" value={money(data.today_sales)} note={`Next bill: ${data.next_invoice_no}`} />
            <Stat label="This month" value={money(data.month_sales)} note={`${data.month_invoices} bills`} />
            <Stat label={`FY ${data.financial_year}`} value={money(data.fy_sales)} note="this financial year" />
            <Stat label="Outstanding" value={money(data.outstanding)} note="unpaid + partial" />
          </div>
          <div className="grid-2">
            <section className="card">
              <h2>Sales — last 14 days</h2>
              <SalesChart days={data.daily_sales} />
            </section>
            <section className="card">
              <h2>Low stock</h2>
              {data.low_stock.length === 0 ? (
                <Empty>All products are above their alert level.</Empty>
              ) : (
                <ul className="list">
                  {data.low_stock.map((p) => (
                    <li key={p.id}>
                      <span>{p.name}</span>
                      <span className={p.stock_qty <= 0 ? "text-danger" : "text-warn"}>{qty(p.stock_qty)} {p.unit}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
          <section className="card">
            <h2>Recent bills</h2>
            {data.recent_invoices.length === 0 ? (
              <Empty>No bills yet. <Link to="/invoices/new">Create the first one</Link>.</Empty>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Invoice</th><th>Date</th><th>Customer</th><th className="num">Total</th><th>Status</th></tr></thead>
                  <tbody>
                    {data.recent_invoices.map((i) => (
                      <tr key={i.id}>
                        <td><Link to={`/invoices/${i.id}`}>{i.invoice_no}</Link></td>
                        <td>{date(i.invoice_date)}</td>
                        <td>{i.customer_name}</td>
                        <td className="num">{money(i.grand_total)}</td>
                        <td><StatusBadge status={i.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
