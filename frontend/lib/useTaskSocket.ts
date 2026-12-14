"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";
import { AgentEvent, TaskState, applyEvent, initialState } from "@/lib/progress";

export const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
export const SAVED_TASK = "agent-task-id"; // 浏览器 localStorage 里的键名
export const RETRY_DELAY_MS = 2000; // 断线后多久重连
export const MAX_RETRIES = 5; // 最多重连几次

export type TaskAction = AgentEvent | "reset";

export function taskReducer(state: TaskState, action: TaskAction): TaskState {
  return action === "reset" ? initialState : applyEvent(state, action);
}

type Payload = { prompt: string } | { task_id: string; last_seq: number };

/** 管理一条任务的生命周期：开新任务、断线重连（按 last_seq 补齐）、刷新后恢复。 */
export function useTaskSocket() {
  const [state, dispatch] = useReducer(taskReducer, initialState);
  // ref 保存最新值，给 WebSocket 的回调用（回调里读不到最新的 state）
  const lastSeq = useRef(0);
  const finished = useRef(false);
  const retries = useRef(0);

  const connect = useCallback((payload: Payload) => {
    // 用函数声明（会被提升），这样 onclose 里可以递归调用自己来重连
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
        if (finished.current) return; // 任务已经结束（收到 done / error），正常关闭
        const taskId = localStorage.getItem(SAVED_TASK);
        if (taskId && retries.current < MAX_RETRIES) {
          // 网络断了但任务没完：2 秒后带 last_seq 重连，只补缺少的事件
          retries.current += 1;
          setTimeout(() => open({ task_id: taskId, last_seq: lastSeq.current }), RETRY_DELAY_MS);
        } else if (taskId) {
          // 重试次数用完了：提示用户。task_id 保留着，稍后刷新页面还能补齐
          dispatch({
            type: "error",
            message: `连接后端失败，已重试 ${MAX_RETRIES} 次，请稍后刷新页面`,
          });
        } else {
          dispatch({ type: "error", message: "连接后端失败，后端启动了吗？" });
        }
      };
    }
    open(payload);
  }, []);

  // 页面打开（或刷新）时：如果有没跑完的任务，从第 0 条开始补，重建整页进度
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
