import { createContext, useContext, useEffect, useState } from "react";
import { apiRequest } from "./api.js";

const AuthContext = createContext(null);

// Keeps track of who is logged in and shares it with every page.
// The JWT token is saved in localStorage so a page refresh keeps you logged in.
export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("token"));
  const [user, setUser] = useState(null);

  // Whenever the token changes, ask the backend who we are (GET /auth/me).
  // If the token is bad or expired, log out.
  useEffect(() => {
    if (!token) return;
    apiRequest("/auth/me", { token })
      .then(setUser)
      .catch(() => logout());
  }, [token]);

  // Send email + password to POST /auth/login and save the token we get back.
  async function login(email, password) {
    const data = await apiRequest("/auth/login", { method: "POST", body: { email, password } });
    localStorage.setItem("token", data.access_token);
    setUser(null);
    setToken(data.access_token);
  }

  // Forget the token and the user.
  function logout() {
    localStorage.removeItem("token");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ token, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

// Lets any component read { token, user, login, logout }.
export function useAuth() {
  return useContext(AuthContext);
}
