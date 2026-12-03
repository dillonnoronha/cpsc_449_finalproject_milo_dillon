// Where the FastAPI backend lives. Set VITE_API_BASE_URL in frontend/.env.local to change it.
export const API_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// Same address but ws:// (or wss:// on https) for the live task updates socket.
export const WS_URL = API_URL.replace(/^http/, "ws") + "/ws/tasks";

// Call the backend. Adds the login token if we have one, sends/reads JSON,
// and throws an Error with the backend's message when the request fails.
export async function apiRequest(path, { method = "GET", body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const response = await fetch(API_URL + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 204) return null; // e.g. DELETE has no body
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(readErrorMessage(data, response.status));
    error.status = response.status;
    throw error;
  }
  return data;
}

// Pull a human-readable message out of a FastAPI error response.
function readErrorMessage(data, status) {
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) return "Please check the form fields and try again.";
  return `Request failed (HTTP ${status}).`;
}
