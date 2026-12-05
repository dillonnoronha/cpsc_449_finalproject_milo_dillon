import { useEffect, useRef, useState } from "react";
import { WS_URL } from "./api.js";

// Connects to the backend's /ws/tasks WebSocket and calls onChange() whenever
// this user's tasks change (in this tab or any other tab/browser).
// Returns "connecting", "live", or "offline" so the page can show it.
export function useTaskSocket(token, onChange) {
  const [status, setStatus] = useState("connecting");
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useEffect(() => {
    if (!token) return;
    let socket;
    let retryTimer;
    let stopped = false;

    // Open the socket (also used to reconnect after it drops).
    function connect() {
      setStatus("connecting");
      socket = new WebSocket(WS_URL);

      // 1) The backend wants our token as the first message (never in the URL).
      socket.onopen = () => socket.send(token);

      // 2) "ready" (just connected) or "tasks.changed" both mean: reload the tasks.
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.type === "ready") setStatus("live");
        onChangeRef.current();
      };

      // 3) If it drops, try again in 3 seconds. Code 1008 means our token was
      //    rejected or expired, so retrying won't help.
      socket.onclose = (event) => {
        setStatus("offline");
        if (!stopped && event.code !== 1008) retryTimer = setTimeout(connect, 3000);
      };
    }

    connect();

    // Clean up when the page closes or the user logs out.
    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      socket.close();
    };
  }, [token]);

  return status;
}
