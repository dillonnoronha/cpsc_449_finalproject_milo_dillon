import { apiRequest } from "../api.js";

// Small bar on the dashboard to connect or disconnect Google Calendar.
// `status` comes from GET /auth/google/status: { configured, connected }.
export default function GoogleCalendarBar({ status, token, onChange, onMessage }) {
  // Nothing to show if the server has no Google keys set up.
  if (!status.configured) return null;

  // Ask the backend for Google's sign-in URL, then send the browser there.
  // Google sends the browser back to the dashboard when it's done.
  async function connect() {
    try {
      const data = await apiRequest("/auth/google/start", { token });
      window.location.href = data.url;
    } catch (err) {
      onMessage(err.message);
    }
  }

  // DELETE /auth/google: forget the saved Google login.
  async function disconnect() {
    try {
      await apiRequest("/auth/google", { method: "DELETE", token });
      onMessage("Google Calendar disconnected.");
      onChange();
    } catch (err) {
      onMessage(err.message);
    }
  }

  return (
    <div className="card row space-between google-bar">
      {status.connected ? (
        <>
          <span>📅 Google Calendar connected</span>
          <button className="secondary" onClick={disconnect}>Disconnect</button>
        </>
      ) : (
        <>
          <span>📅 Connect Google Calendar to add task due dates to your calendar.</span>
          <button onClick={connect}>Connect Google Calendar</button>
        </>
      )}
    </div>
  );
}
