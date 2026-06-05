export const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export function buildHeaders(token?: string, extra?: HeadersInit): HeadersInit {
  return {
    ...(extra || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

export async function parseError(response: Response, fallback: string): Promise<string> {
  try {
    const text = await response.text();
    if (!text) return fallback;
    return text;
  } catch {
    return fallback;
  }
}

export async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(await parseError(response, "请求失败"));
  }
  return response.json();
}
