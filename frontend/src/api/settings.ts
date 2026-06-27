import { http } from "./client";
import type { AiModel } from "../types";

export const settingsApi = {
  listModels: () => http.get<AiModel[]>("/api/ai-models"),
  createModel: (body: Partial<AiModel> & { api_key?: string }) =>
    http.post<AiModel>("/api/ai-models", body),
  updateModel: (id: number, body: Partial<AiModel> & { api_key?: string }) =>
    http.put<AiModel>(`/api/ai-models/${id}`, body),
  removeModel: (id: number) => http.delete(`/api/ai-models/${id}`),
  getSettings: () => http.get<Record<string, string>>("/api/settings"),
  updateSettings: (settings: Record<string, any>) =>
    http.post<Record<string, string>>("/api/settings", { settings }),
};
