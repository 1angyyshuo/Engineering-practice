import { http } from "./client";
import type { EvalCase, EvalResult } from "../types";

export const evalApi = {
  listCases: (ds_id?: number) =>
    http.get<EvalCase[]>("/api/eval/cases", { params: ds_id ? { ds_id } : {} }),
  createCase: (body: Partial<EvalCase>) => http.post<EvalCase>("/api/eval/cases", body),
  updateCase: (id: number, body: Partial<EvalCase>) =>
    http.put<EvalCase>(`/api/eval/cases/${id}`, body),
  removeCase: (id: number) => http.delete(`/api/eval/cases/${id}`),
  run: (datasource_id?: number) =>
    http.post<EvalResult>("/api/eval/run", { datasource_id: datasource_id ?? null }),
};
