import type { ApiErrorBody, ApiSuccess } from "../types/api";

const TOKEN_KEY = "medisphere_access_token";
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") || "/api/v1";

export class ApiClientError extends Error {
  status: number;
  code: string;
  details: Array<{ field?: string; message: string }>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Array<{ field?: string; message: string }> = []
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<ApiSuccess<T>> {
  const token = getStoredToken();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const text = await response.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = null;
  }

  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/login")) {
      setStoredToken(null);
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("medisphere:unauthorized"));
      }
    }
    const errBody = parsed as ApiErrorBody | null;
    const code = errBody?.error?.code ?? "REQUEST_FAILED";
    const message =
      errBody?.error?.message ??
      (response.status >= 500
        ? import.meta.env.DEV
          ? `Backend service unavailable (HTTP ${response.status}). Please verify the Medisphere API server is running on port 8000.`
          : `Medisphere API service is temporarily unavailable (HTTP ${response.status}).`
        : `Request failed with status ${response.status}`);
    const details = errBody?.error?.details ?? [];
    throw new ApiClientError(response.status, code, message, details);
  }

  return parsed as ApiSuccess<T>;
}
