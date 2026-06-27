import { create } from "zustand";
import { http } from "../api/client";

interface AuthState {
  username: string | null;
  setToken: (token: string, username: string) => void;
  logout: () => void;
  loadMe: () => Promise<void>;
}

export const useAuth = create<AuthState>((set) => ({
  username: localStorage.getItem("lq_user") || null,
  setToken: (token, username) => {
    localStorage.setItem("lq_token", token);
    localStorage.setItem("lq_user", username);
    set({ username });
  },
  logout: () => {
    localStorage.removeItem("lq_token");
    localStorage.removeItem("lq_user");
    set({ username: null });
  },
  loadMe: async () => {
    try {
      const { data } = await http.get("/api/auth/me");
      set({ username: data.username });
    } catch {
      /* ignore */
    }
  },
}));
