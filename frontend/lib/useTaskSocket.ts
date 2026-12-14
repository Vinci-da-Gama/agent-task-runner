"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";
import { AgentEvent, TaskState, applyEvent, initialState } from "@/lib/progress";

export const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
export const SAVED_TASK = "agent-task-id"; // key used in browser localStorage
export const RETRY_DELAY_MS = 2000; // wait before reconnecting after a drop
export const MAX_RETRIES = 5; // maximum number of reconnect attempts

export type TaskAction = AgentEvent | "reset";

export function taskReducer(state: TaskState, action: TaskAction): TaskState {
  return action === "reset" ? initialState : applyEvent(state, action);
}

type Payload = { prompt: string } | { task_id: string; last_seq: number };

/** Manages one task's lifecycle: start a task, reconnect and catch up by last_seq,
 * and resume after a page refresh. */
export function useTaskSocket() {
  const [state, dispatch] = useReducer(taskReducer, initialState);
  // refs hold the latest values for WebSocket callbacks (callbacks cannot see fresh state)
  const lastSeq = useRef(0);
  const finished = useRef(false);
  const retries = useRef(0);

  const connect = useCallback((payload: Payload) => {
    // a function declaration (hoisted) so onclose can call it recursively to reconnect
    function open(p: Payload) {
      const ws = new WebSocket(WS_URL);
      ws.onopen = () => ws.send(JSON.stringify(p));
      ws.onmessage = (msg) => {
        const e = JSON.parse(msg.data) as AgentEvent;
        retries.current = 0;
        if (e.type === "started") localStorage.setItem(SAVED_TASK, e.task_id);
        if (e.type !== "started" && e.seq) lastSeq.current = Math.max(lastSeq.current, e.seq);
        if (e.type === "done" || e.type === "error") {
          finished.current = true;
          localStorage.removeItem(SAVED_TASK);
        }
        dispatch(e);
      };
      ws.onclose = () => {
        if (finished.current) return; // task already finished (done / error): normal close
        const taskId = localStorage.getItem(SAVED_TASK);
        if (taskId && retries.current < MAX_RETRIES) {
          // network dropped but the task is still running: reconnect with last_seq
          // after 2 seconds and only fetch the missing events
          retries.current += 1;
          setTimeout(() => open({ task_id: taskId, last_seq: lastSeq.current }), RETRY_DELAY_MS);
        } else if (taskId) {
          // out of retries: tell the user. task_id stays saved, so a later refresh can
          // still catch up
          dispatch({
            type: "error",
            message: `Backend unreachable after ${MAX_RETRIES} retries. Try refreshing the page later.`,
          });
        } else {
          dispatch({ type: "error", message: "Cannot reach the backend. Is it running?" });
        }
      };
    }
    open(payload);
  }, []);

  // When the page opens (or is refreshed): if a task is still unfinished, replay from
  // seq 0 to rebuild the whole progress list
  useEffect(() => {
    const taskId = localStorage.getItem(SAVED_TASK);
    if (taskId) connect({ task_id: taskId, last_seq: 0 });
  }, [connect]);

  const start = useCallback(
    (prompt: string) => {
      dispatch("reset");
      lastSeq.current = 0;
      finished.current = false;
      retries.current = 0;
      connect({ prompt });
    },
    [connect],
  );

  return { state, start };
}
