import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Alert, Field, Modal, PageHead } from "../components/ui";
import { useLoader } from "../hooks";

export default function Users() {
  const { user: me } = useAuth();
  const { data, error, reload } = useLoader(() => api.get("/users"), []);
  const [editing, setEditing] = useState(null);
  const [actionError, setActionError] = useState("");

  async function toggleActive(u) {
    setActionError("");
    try {
      await api.patch(`/users/${u.id}`, { is_active: !u.is_active });
      reload();
    } catch (e) {
      setActionError(e.message);
    }
  }

  return (
    <>
      <PageHead title="Users">
        <button className="btn btn-primary" onClick={() => setEditing("new")}>+ Add user</button>
      </PageHead>
      <p className="muted">Staff can bill, manage customers, products and payments. Only admins can cancel bills, delete records, change shop details and manage users.</p>
      <Alert>{error || actionError}</Alert>
      <div className="card">
        {data && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Status</th><th /></tr></thead>
              <tbody>
                {data.map((u) => (
                  <tr key={u.id}>
                    <td className="mono">{u.username}</td>
                    <td>{u.full_name}</td>
                    <td className="cap">{u.role}</td>
                    <td>{u.is_active ? "Active" : <span className="muted">Disabled</span>}</td>
                    <td className="num row-actions">
                      <button className="btn btn-link" onClick={() => setEditing(u)}>Edit</button>
                      {u.id !== me.id && (
                        <button className="btn btn-link" onClick={() => toggleActive(u)}>{u.is_active ? "Disable" : "Enable"}</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {editing && (
        <Modal title={editing === "new" ? "New user" : `Edit ${editing.username}`} onClose={() => setEditing(null)}>
          <UserForm user={editing === "new" ? null : editing} isSelf={editing !== "new" && editing.id === me.id} onDone={() => { setEditing(null); reload(); }} onCancel={() => setEditing(null)} />
        </Modal>
      )}
    </>
  );
}

function UserForm({ user, isSelf, onDone, onCancel }) {
  const [username, setUsername] = useState(user?.username ?? "");
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [role, setRole] = useState(user?.role ?? "staff");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      if (user) {
        await api.patch(`/users/${user.id}`, { full_name: fullName, role, ...(password ? { password } : {}) });
      } else {
        await api.post("/users", { username, full_name: fullName, role, password });
      }
      onDone();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="form-grid" onSubmit={submit}>
      <Alert>{error}</Alert>
      <Field label="Username" hint="3–50 letters, numbers, . _ -">
        <input value={username} onChange={(e) => setUsername(e.target.value)} disabled={Boolean(user)} required pattern="[A-Za-z0-9_.\-]{3,50}" autoFocus={!user} />
      </Field>
      <Field label="Full name"><input value={fullName} onChange={(e) => setFullName(e.target.value)} maxLength={100} /></Field>
      <Field label="Role">
        <select value={role} onChange={(e) => setRole(e.target.value)} disabled={isSelf}>
          <option value="staff">Staff</option>
          <option value="admin">Admin</option>
        </select>
      </Field>
      <Field label={user ? "Reset password" : "Password"} hint={user ? "Leave blank to keep. Signs the user out." : "At least 8 characters"}>
        <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} maxLength={72} required={!user} />
      </Field>
      <div className="form-actions span-2">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button>
        <button className="btn btn-primary">Save user</button>
      </div>
    </form>
  );
}
