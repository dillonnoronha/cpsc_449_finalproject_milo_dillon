import { useEffect, useState } from "react";
import { apiRequest } from "../api.js";
import { countTasks } from "../taskUtils.js";

// Shows task totals and the completion percentage.
// Uses the backend's GET /analytics. If that call fails, it counts the
// tasks already loaded on the page instead.
export default function TaskStats({ tasks, token }) {
  const [stats, setStats] = useState(countTasks(tasks));

  // Re-check the numbers every time the task list changes.
  useEffect(() => {
    apiRequest("/analytics", { token })
      .then(setStats)
      .catch(() => setStats(countTasks(tasks)));
  }, [tasks, token]);

  return (
    <div className="stats">
      <div className="card stat"><b>{stats.total_tasks}</b> total</div>
      <div className="card stat"><b>{stats.todo}</b> to do</div>
      <div className="card stat"><b>{stats.in_progress}</b> in progress</div>
      <div className="card stat"><b>{stats.completed}</b> completed</div>
      <div className="card stat"><b>{stats.completion_rate}%</b> done</div>
      {/* Only the backend's /analytics knows about overdue tasks. */}
      {stats.overdue !== undefined && <div className="card stat"><b>{stats.overdue}</b> overdue</div>}
    </div>
  );
}
