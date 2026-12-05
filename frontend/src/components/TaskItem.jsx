import { STATUS_LABELS, formatDue } from "../taskUtils.js";

// One task in the list: title, due date, holiday warning, and action buttons
// (status, edit, email reminder, add to Google Calendar, delete).
export default function TaskItem({ task, holiday, onStatusChange, onEdit, onDelete, onRemind, calendarConnected, onAddToCalendar }) {
  return (
    <li className={`card task ${task.status}`}>
      <div className="task-main">
        <h3>{task.title}</h3>
        {task.description && <p>{task.description}</p>}
        <p className="muted">Due: {formatDue(task.due_date)}</p>
        {holiday && (
          <p className="holiday">
            Heads up: near {holiday.name} ({holiday.date})
          </p>
        )}
      </div>
      <div className="task-actions">
        <select value={task.status} onChange={(e) => onStatusChange(task, e.target.value)}>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <button className="secondary" onClick={() => onEdit(task)}>Edit</button>
        {/* Reminders need a due date, so the button is off until the task has one. */}
        <button
          className="secondary"
          onClick={() => onRemind(task)}
          disabled={!task.due_date}
          title={task.due_date ? "Email a reminder" : "Add a due date first"}
        >
          Email reminder
        </button>
        {/* Only shown once Google Calendar is connected; needs a due date too. */}
        {calendarConnected && task.google_event_id && <span className="muted">📅 In calendar</span>}
        {calendarConnected && !task.google_event_id && (
          <button
            className="secondary"
            onClick={() => onAddToCalendar(task)}
            disabled={!task.due_date}
            title={task.due_date ? "Add to Google Calendar" : "Add a due date first"}
          >
            Add to Calendar
          </button>
        )}
        <button className="danger" onClick={() => onDelete(task)}>Delete</button>
      </div>
    </li>
  );
}
