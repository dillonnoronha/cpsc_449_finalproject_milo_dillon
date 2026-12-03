import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";

// Only signed-in users can see the page inside; everyone else is sent to /login.
function ProtectedRoute({ children }) {
  const { token, user } = useAuth();
  if (!token) return <Navigate to="/login" replace />;
  if (!user) return <p className="page">Loading...</p>;
  return children;
}

// Only admins can see the page inside. This just hides the page in the browser;
// the real security check is the backend's AdminUser guard on /admin/users.
function AdminRoute({ children }) {
  const { user } = useAuth();
  return (
    <ProtectedRoute>
      {user?.role === "admin" ? children : <Navigate to="/" replace />}
    </ProtectedRoute>
  );
}

// Top bar with links. The Admin link only shows for admins.
function NavBar() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return (
    <nav className="navbar">
      <strong>Task Manager</strong>
      <Link to="/">Dashboard</Link>
      {user.role === "admin" && <Link to="/admin">Admin</Link>}
      <span className="spacer" />
      <span>
        {user.name} ({user.role})
      </span>
      <button onClick={logout}>Log out</button>
    </nav>
  );
}

// The list of pages (client-side routes) in the app.
export default function App() {
  return (
    <>
      <NavBar />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
        <Route path="/admin" element={<AdminRoute><AdminPage /></AdminRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
