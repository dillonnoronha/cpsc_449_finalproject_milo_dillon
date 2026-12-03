import { useState } from "react";
import { STATUS_LABELS, toInputValue } from "../taskUtils.js";

// Form used for both "Add task" and "Edit task".
// `task` is the task being edited (or undefined for a new one).
// `onSave` gets the fields to send to the backend.
export default function TaskForm({ task, onSave, onCancel }) {
  const [title, setTitle] = useState(task?.title || "");
  const [description, setDescription] = useState(task?.description || "");
  const [status, setStatus] = useState(task?.status || "todo");
  const [due, setDue] = useState(toInputValue(task?.due_date));

  // Package the form values the way the backend expects and pass them up.
  function handleSubmit(event) {
    event.preventDefault();
    onSave({
      title,
      description: description || null,
      status,
      // The backend wants a full date-time with a time zone, so convert to ISO (UTC).
      due_date: due ? new Date(due).toISOString() : null,
    });
    if (!task) {
      // Clear the "Add task" form after saving.
      setTitle("");
      setDescription("");
      setStatus("todo");
      setDue("");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="card form">
      <input placeholder="Task title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={255} />
      <textarea placeholder="Description (optional)" value={description} onChange={(e) => setDescription(e.target.value)} />
      <div className="row">
        <label>
          Due
          <input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} />
        </label>
        <label>
          Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {Object.entries(STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="row">
        <button type="submit">{task ? "Save changes" : "Add task"}</button>
        {onCancel && <button type="button" className="secondary" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}
