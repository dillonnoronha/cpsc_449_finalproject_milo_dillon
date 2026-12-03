import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { apiRequest } from "../api.js";
import { useAuth } from "../auth.jsx";

// Sign-up form. Sends name, email, and password to POST /auth/register
// (Kamilo's backend route), then logs the new user in.
export default function RegisterPage() {
  const { token, login } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  // Already logged in? Skip this page.
  if (token) return <Navigate to="/" replace />;

  // Called when the form is submitted.
  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    try {
      await apiRequest("/auth/register", { method: "POST", body: { name, email, password } });
      await login(email, password);
      navigate("/");
    } catch (err) {
      // 404/405 means the backend route hasn't been added yet.
      if (err.status === 404 || err.status === 405) {
        setError("Registration isn't available on the backend yet. Use a demo account for now.");
      } else {
        setError(err.message);
      }
    }
  }

  return (
    <div className="page narrow">
      <h1>Create an account</h1>
      <form onSubmit={handleSubmit} className="card form">
        <label>
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label>
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
        </label>
        {error && <p className="error">{error}</p>}
        <button type="submit">Register</button>
      </form>
      <p>
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </div>
  );
}
