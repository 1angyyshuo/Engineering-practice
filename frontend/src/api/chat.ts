import { http } from "./client";
import type { ChatSession } from "../types";

export interface StreamCallbacks {
  onStep?: (s: { tool: string; summary: string; level?: string }) => void;
  onSql?: (sql: string) => void;
  onData?: (data: any) => void;
  onChart?: (chart: any) => void;
  onError?: (msg: string) => void;
  onFinish?: (payload: { success: boolean; sql: string; error: string }) => void;
}

export const chatApi = {
  listSessions: (ds_id?: number) =>
    http.get<ChatSession[]>("/api/chat/sessions", { params: ds_id ? { ds_id } : {} }),
  createSession: (datasource_id: number, title = "新对话") =>
    http.post<ChatSession>("/api/chat/sessions", { datasource_id, title }),
  getSession: (id: number) => http.get<any>(`/api/chat/sessions/${id}`),
  renameSession: (id: number, title: string) =>
    http.put(`/api/chat/sessions/${id}`, { title }),
  removeSession: (id: number) => http.delete(`/api/chat/sessions/${id}`),
  recommended: (datasource_id: number, top_k = 5) =>
    http.post<{ questions: string[] }>("/api/chat/recommended", { datasource_id, top_k }),

  /** Stream an agent Q&A via SSE (fetch + ReadableStream). */
  ask: async (sessionId: number, question: string, cb: StreamCallbacks): Promise<void> => {
    const token = localStorage.getItem("lq_token") || "";
    const resp = await fetch(`/api/chat/sessions/${sessionId}/messages`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
        Accept: "text/event-stream",
      },
      body: JSON.stringify({ question }),
    });
    if (!resp.ok || !resp.body) {
      cb.onError?.(`请求失败 (${resp.status})`);
      return;
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const part of parts) {
        const ev = parseEvent(part);
        if (!ev) continue;
        switch (ev.event) {
          case "step":
            cb.onStep?.(ev.data);
            break;
          case "sql":
            cb.onSql?.(ev.data.sql);
            break;
          case "data":
            cb.onData?.(ev.data);
            break;
          case "chart":
            cb.onChart?.(ev.data);
            break;
          case "error":
            cb.onError?.(ev.data.message);
            break;
          case "finish":
            cb.onFinish?.(ev.data);
            break;
        }
      }
    }
  },
};

function parseEvent(raw: string): { event: string; data: any } | null {
  let event = "";
  let dataStr = "";
  for (const line of raw.split("\n")) {
    if (line.startsWith("event: ")) event = line.slice(7);
    else if (line.startsWith("data: ")) dataStr += line.slice(6);
  }
  if (!event) return null;
  try {
    return { event, data: JSON.parse(dataStr) };
  } catch {
    return null;
  }
}
