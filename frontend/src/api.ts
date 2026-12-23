import axios from "axios";

export interface Account {
  id: number;
  username: string;
  role: "SUPER_ADMIN" | "USER";
}

export interface Classroom {
  id: string;
  name: string;
  archived: boolean;
  description?: string;
  version?: number;
}

export const api = axios.create({ baseURL: "/api/", timeout: 20000 });
let csrfToken = "";

export function setCsrfToken(token: string) {
  csrfToken = token;
}

api.interceptors.request.use((config) => {
  if (csrfToken) config.headers["X-CSRFToken"] = csrfToken;
  return config;
});

api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401)
    window.dispatchEvent(new Event("auth-expired"));
  return Promise.reject(error);
});

export function errorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) return "操作未能完成，请重试。";
  const data = error.response?.data;
  if (!data) return "连接未能完成，请检查服务状态后重试。";
  if (error.response?.status === 400 && data.errors) {
    const values = Object.values(data.errors).flat();
    if (values.length) return values.join(" ");
  }
  return data.message || "操作未能完成，请刷新后重试。";
}
