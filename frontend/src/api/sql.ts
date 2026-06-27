import { http } from "./client";
import type { ExecuteResult } from "../types";

export const sqlApi = {
  execute: (datasource_id: number, sql: string, dry_run = false, row_limit?: number) =>
    http.post<ExecuteResult & { dry_run?: boolean }>("/api/sql/execute", {
      datasource_id,
      sql,
      dry_run,
      row_limit,
    }),
  format: (sql: string, datasource_type?: string) =>
    http.post<{ sql: string }>("/api/sql/format", { sql, datasource_type }),
  transpile: (sql: string, target: string, source?: string) =>
    http.post<{ sql: string }>("/api/sql/transpile", { sql, target, source }),
  ai: (action: string, datasource_id: number, sql: string, target?: string) =>
    http.post<{ text: string }>(`/api/sql/ai/${action}`, {
      datasource_id,
      sql,
      action,
      target,
    }),
  listSaved: (ds_id?: number) =>
    http.get<any[]>("/api/sql/saved", { params: ds_id ? { ds_id } : {} }),
  save: (body: { name: string; sql: string; datasource_id: number; pinned: boolean }) =>
    http.post<any>("/api/sql/saved", body),
  togglePin: (id: number) => http.post<any>(`/api/sql/saved/${id}/pin`),
  removeSaved: (id: number) => http.delete(`/api/sql/saved/${id}`),
  history: (ds_id?: number) =>
    http.get<any[]>("/api/sql/history", { params: ds_id ? { ds_id } : {} }),
  exportUrl: () => "/api/sql/export",
};
