import { useEffect, useState } from "react";
import { apiRequest } from "../api.js";
import { useAuth } from "../auth.jsx";

// Admin-only page: a table of every user from GET /admin/users.
// The backend returns 403 to non-admins, so this data is protected server-side.
export default function AdminPage() {
  const { token } = useAuth();
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");

  // Load the user list once when the page opens.
  useEffect(() => {
    apiRequest("/admin/users", { token })
      .then(setUsers)
      .catch((err) => setError(err.message));
  }, [token]);

  return (
    <div className="page">
      <h1>Admin: all users</h1>
      {error && <p className="error">{error}</p>}
      <table className="card">
        <thead>
          <tr>
            <th>ID</th>
            <th>Name</th>
            <th>Email</th>
            <th>Role</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id}>
              <td>{u.id}</td>
              <td>{u.name}</td>
              <td>{u.email}</td>
              <td>{u.role}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
