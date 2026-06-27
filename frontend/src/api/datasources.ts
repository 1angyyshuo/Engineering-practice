import { http } from "./client";
import type { DataSource, TreeNode, TableSchema } from "../types";

export const datasourceApi = {
  list: () => http.get<DataSource[]>("/api/datasources"),
  create: (body: Partial<DataSource> & { password?: string }) =>
    http.post<DataSource>("/api/datasources", body),
  update: (id: number, body: Partial<DataSource> & { password?: string }) =>
    http.put<DataSource>(`/api/datasources/${id}`, body),
  remove: (id: number) => http.delete(`/api/datasources/${id}`),
  test: (body: Partial<DataSource> & { password?: string }) =>
    http.post<{ ok: boolean; message: string }>("/api/datasources/test", body),
  testById: (id: number) =>
    http.post<{ ok: boolean; message: string }>(`/api/datasources/${id}/test`),
  tree: (id: number) => http.get<TreeNode>(`/api/datasources/${id}/tree`),
  schema: (id: number, table: string, schema?: string) =>
    http.get<TableSchema>(`/api/datasources/${id}/tables/${table}/schema`, {
      params: schema ? { schema } : {},
    }),
};
