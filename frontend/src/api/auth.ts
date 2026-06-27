import { http } from "./client";

export const authApi = {
  login: (username: string, password: string) =>
    http.post<{ access_token: string; username: string }>("/api/auth/login", {
      username,
      password,
    }),
};
