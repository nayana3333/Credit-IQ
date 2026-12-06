import axios from "axios";

import { clearSession, getToken } from "./session";

// The API is served from the same address as the web app, so a relative path is enough.
export const api = axios.create({ baseURL: "/api/v1" });

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// A missing, expired or malformed token means the session is over: go back to the sign-in page.
// Sign-in and register calls are left alone so their own error message can be shown.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const isAuthCall = String(error.config?.url || "").startsWith("/auth/");
    if ([401, 422].includes(status) && !isAuthCall) {
      clearSession();
      window.location.assign("/login");
    }
    return Promise.reject(error);
  }
);
