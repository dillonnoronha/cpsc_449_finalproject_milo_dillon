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

  // Give up after 10 seconds so a stuck request shows an error instead of hanging.
  let response;
  try {
    response = await fetch(API_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    // fetch only throws when it never got an answer: backend down, wrong URL, or CORS.
    console.error(`Request to ${API_URL + path} failed. Is the backend running?`);
    throw new Error(`Can't reach the backend at ${API_URL}. Is uvicorn running, and is this page's address in FRONTEND_ORIGINS?`);
  }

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
