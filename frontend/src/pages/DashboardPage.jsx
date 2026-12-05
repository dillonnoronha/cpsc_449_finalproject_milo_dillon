import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api.js";
import { useAuth } from "../auth.jsx";
import TaskForm from "../components/TaskForm.jsx";
import TaskItem from "../components/TaskItem.jsx";
import GoogleCalendarBar from "../components/GoogleCalendarBar.jsx";
import TaskStats from "../components/TaskStats.jsx";
import { findNearbyHoliday, localDay } from "../taskUtils.js";
import { useTaskSocket } from "../useTaskSocket.js";

// The main page: stats, "add task" form, and the user's task list.
// Changes made in another window show up here automatically via the WebSocket.
export default function DashboardPage() {
  const { token } = useAuth();
  const [tasks, setTasks] = useState([]);
  const [holidaysByYear, setHolidaysByYear] = useState({});
  const [editingId, setEditingId] = useState(null);
  const [message, setMessage] = useState("");
  const [google, setGoogle] = useState({ configured: false, connected: false });

  // Load this user's tasks from GET /tasks.
  const loadTasks = useCallback(() => {
    apiRequest("/tasks", { token })
      .then(setTasks)
      .catch((err) => setMessage(err.message));
  }, [token]);

  // Ask the backend if Google Calendar is set up and connected (GET /auth/google/status).
  const loadGoogleStatus = useCallback(() => {
    apiRequest("/auth/google/status", { token })
      .then(setGoogle)
      .catch(() => setGoogle({ configured: false, connected: false }));
  }, [token]);

  // When the page opens: load the Google status, and if we just came back from
  // Google's sign-in page (?google=connected), show a message and clean up the URL.
  useEffect(() => {
    loadGoogleStatus();
    const result = new URLSearchParams(window.location.search).get("google");
    if (result === "connected") setMessage("Google Calendar connected.");
    if (result === "cancelled") setMessage("Google Calendar connection was cancelled.");
    if (result) window.history.replaceState(null, "", "/");
  }, [loadGoogleStatus]);

  // The WebSocket calls loadTasks when it connects and whenever tasks change.
  const liveStatus = useTaskSocket(token, loadTasks);

  // Fetch public holidays (GET /holidays/{year}) for each year that has a due date.
  useEffect(() => {
    const years = new Set(tasks.filter((t) => t.due_date).map((t) => localDay(t.due_date).slice(0, 4)));
    years.forEach((year) => {
      if (holidaysByYear[year]) return; // already loaded
      apiRequest(`/holidays/${year}`)
        .then((list) => setHolidaysByYear((old) => ({ ...old, [year]: list })))
        .catch(() => setHolidaysByYear((old) => ({ ...old, [year]: [] })));
    });
  }, [tasks, holidaysByYear]);

  // Run a backend call, show any error, and reload the list afterwards.
  async function run(action) {
    setMessage("");
    try {
      await action();
    } catch (err) {
      setMessage(err.message);
    }
    loadTasks();
  }

  // POST /tasks with the new task's fields.
  function createTask(fields) {
    run(() => apiRequest("/tasks", { method: "POST", body: fields, token }));
  }

  // PUT /tasks/{id}. The backend replaces every field, so we send them all.
  function updateTask(task, changes) {
    const fields = {
      title: task.title,
      description: task.description,
      status: task.status,
      due_date: task.due_date,
      ...changes,
    };
    run(() => apiRequest(`/tasks/${task.id}`, { method: "PUT", body: fields, token }));
    setEditingId(null);
  }

  // DELETE /tasks/{id} after the user confirms. The backend also removes
  // the task's Google Calendar event if it has one.
  function deleteTask(task) {
    if (!window.confirm(`Delete "${task.title}"?`)) return;
    run(() => apiRequest(`/tasks/${task.id}`, { method: "DELETE", token }));
  }

  // POST /tasks/{id}/reminder, which emails a reminder through Resend.
  // 200 = Resend accepted it, 422 = the task needs a due date first.
  async function remindTask(task) {
    setMessage("");
    try {
      const result = await apiRequest(`/tasks/${task.id}/reminder`, { method: "POST", token });
      setMessage(`Reminder sent for "${task.title}" (email id ${result.message_id}).`);
    } catch (err) {
      if (err.status === 422) setMessage("Add a due date to this task before sending a reminder.");
      else setMessage(`Couldn't send the reminder: ${err.message}`);
    }
  }

  // POST /tasks/{id}/calendar, which creates an event on the user's Google Calendar.
  async function addToCalendar(task) {
    setMessage("");
    try {
      await apiRequest(`/tasks/${task.id}/calendar`, { method: "POST", token });
      setMessage(`Added "${task.title}" to your Google Calendar.`);
    } catch (err) {
      setMessage(`Couldn't add it to your calendar: ${err.message}`);
      if (err.status === 409) loadGoogleStatus(); // not connected anymore
    }
    loadTasks(); // refresh so the task shows "In calendar"
  }

  const allHolidays = Object.values(holidaysByYear).flat();

  return (
    <div className="page">
      <div className="row space-between">
        <h1>My tasks</h1>
        <span className={`live ${liveStatus}`}>● {liveStatus === "live" ? "Live updates on" : liveStatus}</span>
      </div>

      <TaskStats tasks={tasks} token={token} />

      <GoogleCalendarBar status={google} token={token} onChange={loadGoogleStatus} onMessage={setMessage} />

      <h2>Add a task</h2>
      <TaskForm onSave={createTask} />

      {message && <p className="notice">{message}</p>}

      <ul className="task-list">
        {tasks.length === 0 && <p className="muted">No tasks yet. Add one above.</p>}
        {tasks.map((task) =>
          editingId === task.id ? (
            <li key={task.id}>
              <TaskForm task={task} onSave={(fields) => updateTask(task, fields)} onCancel={() => setEditingId(null)} />
            </li>
          ) : (
            <TaskItem
              key={task.id}
              task={task}
              holiday={findNearbyHoliday(task.due_date, allHolidays)}
              onStatusChange={(t, status) => updateTask(t, { status })}
              onEdit={(t) => setEditingId(t.id)}
              onDelete={deleteTask}
              onRemind={remindTask}
              calendarConnected={google.connected}
              onAddToCalendar={addToCalendar}
            />
          )
        )}
      </ul>
    </div>
  );
}
