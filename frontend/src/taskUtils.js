// Small helper functions shared by the dashboard components.

// The three task statuses the backend uses, with friendly labels.
export const STATUS_LABELS = {
  todo: "To do",
  in_progress: "In progress",
  completed: "Completed",
};

// Count tasks by status and work out the completion percentage.
// (Same shape as the planned GET /analytics response.)
export function countTasks(tasks) {
  const total = tasks.length;
  const completed = tasks.filter((t) => t.status === "completed").length;
  const inProgress = tasks.filter((t) => t.status === "in_progress").length;
  const todo = tasks.filter((t) => t.status === "todo").length;
  const rate = total === 0 ? 0 : Math.round((completed / total) * 1000) / 10;
  return { total_tasks: total, completed, in_progress: inProgress, todo, completion_rate: rate };
}

// Show a due date like "Nov 26, 2026, 5:00 PM" in the user's own time zone.
export function formatDue(isoString) {
  if (!isoString) return "No due date";
  return new Date(isoString).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

// Turn a saved due date into the "YYYY-MM-DDTHH:mm" text a datetime-local input needs.
export function toInputValue(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

// Get the "YYYY-MM-DD" calendar day of a due date in the user's time zone.
export function localDay(isoString) {
  return toInputValue(isoString).slice(0, 10);
}

// Find a public holiday within `windowDays` days of a task's due date, or null.
export function findNearbyHoliday(isoString, holidays, windowDays = 3) {
  if (!isoString) return null;
  const due = new Date(localDay(isoString) + "T00:00:00Z");
  const oneDay = 24 * 60 * 60 * 1000;
  return (
    holidays.find((h) => {
      const holiday = new Date(h.date + "T00:00:00Z");
      return Math.abs(holiday - due) / oneDay <= windowDays;
    }) || null
  );
}
