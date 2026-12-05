import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Customers from "./pages/Customers";
import Dashboard from "./pages/Dashboard";
import InvoiceNew from "./pages/InvoiceNew";
import Invoices from "./pages/Invoices";
import InvoiceView from "./pages/InvoiceView";
import Login from "./pages/Login";
import Products from "./pages/Products";
import Settings from "./pages/Settings";
import Users from "./pages/Users";

export default function App() {
  const { user, loading, isAdmin } = useAuth();

  if (loading) return <div className="splash">Loading…</div>;
  if (!user) return <Login />;

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="invoices" element={<Invoices />} />
        <Route path="invoices/new" element={<InvoiceNew />} />
        <Route path="invoices/:id" element={<InvoiceView />} />
        <Route path="customers" element={<Customers />} />
        <Route path="products" element={<Products />} />
        <Route path="settings" element={<Settings />} />
        {isAdmin && <Route path="users" element={<Users />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
