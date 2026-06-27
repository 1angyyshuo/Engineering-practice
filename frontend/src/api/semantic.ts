import { http } from "./client";
import type {
  Terminology,
  Relation,
  Scope,
  Metric,
  Annotation,
} from "../types";

const wrap = {
  terminology: {
    list: (ds_id?: number) =>
      http.get<Terminology[]>("/api/terminology", { params: ds_id ? { ds_id } : {} }),
    create: (body: Partial<Terminology>) => http.post<Terminology>("/api/terminology", body),
    update: (id: number, body: Partial<Terminology>) =>
      http.put<Terminology>(`/api/terminology/${id}`, body),
    remove: (id: number) => http.delete(`/api/terminology/${id}`),
  },
  relations: {
    list: (ds_id?: number) =>
      http.get<Relation[]>("/api/relations", { params: ds_id ? { ds_id } : {} }),
    create: (body: Partial<Relation>) => http.post<Relation>("/api/relations", body),
    update: (id: number, body: Partial<Relation>) =>
      http.put<Relation>(`/api/relations/${id}`, body),
    remove: (id: number) => http.delete(`/api/relations/${id}`),
  },
  scopes: {
    list: (ds_id?: number) =>
      http.get<Scope[]>("/api/knowledge-scopes", { params: ds_id ? { ds_id } : {} }),
    create: (body: Partial<Scope>) => http.post<Scope>("/api/knowledge-scopes", body),
    update: (id: number, body: Partial<Scope>) =>
      http.put<Scope>(`/api/knowledge-scopes/${id}`, body),
    remove: (id: number) => http.delete(`/api/knowledge-scopes/${id}`),
  },
  metrics: {
    list: (ds_id?: number) =>
      http.get<Metric[]>("/api/metrics", { params: ds_id ? { ds_id } : {} }),
    create: (body: Partial<Metric>) => http.post<Metric>("/api/metrics", body),
    update: (id: number, body: Partial<Metric>) => http.put<Metric>(`/api/metrics/${id}`, body),
    remove: (id: number) => http.delete(`/api/metrics/${id}`),
  },
  annotations: {
    list: (ds_id?: number, table_name?: string) =>
      http.get<Annotation[]>("/api/annotations", {
        params: { ...(ds_id ? { ds_id } : {}), ...(table_name ? { table_name } : {}) },
      }),
    upsert: (body: Partial<Annotation>) => http.post<Annotation>("/api/annotations", body),
    remove: (id: number) => http.delete(`/api/annotations/${id}`),
  },
  search: (datasource_id: number, question: string, top_k = 6) =>
    http.post<
      { kind: string; key: string; content: string; similarity: number }[]
    >("/api/knowledge/search", { datasource_id, question, top_k }),
  reindex: (datasource_id: number) =>
    http.post<{ total: number }>("/api/knowledge/reindex", { datasource_id }),
};

export const semanticApi = wrap;
