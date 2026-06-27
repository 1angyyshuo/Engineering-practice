import axios from "axios";

export const http = axios.create({ baseURL: "" });

http.interceptors.request.use((config) => {
  const tok = localStorage.getItem("lq_token");
  if (tok) config.headers.Authorization = `Bearer ${tok}`;
  return config;
});

http.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err?.response?.status === 401) {
      localStorage.removeItem("lq_token");
      if (!location.pathname.startsWith("/login")) location.href = "/login";
    }
    return Promise.reject(err);
  }
);
