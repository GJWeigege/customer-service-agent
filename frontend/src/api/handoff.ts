import { API_BASE, apiFetch, buildHeaders } from "./client";
import type { SessionSummary } from "../types";

export async function requestHandoff(
  token: string,
  sessionId: string,
  reason?: string
): Promise<SessionSummary> {
  return apiFetch(`${API_BASE}/chat/sessions/${sessionId}/handoff`, {
    method: "POST",
    headers: buildHeaders(token, { "Content-Type": "application/json" }),
    body: JSON.stringify({ reason: reason || null }),
  });
}

export async function fetchHandoffQueue(token: string): Promise<SessionSummary[]> {
  const data = await apiFetch<{ sessions?: SessionSummary[] }>(`${API_BASE}/chat/handoff/queue`, {
    headers: buildHeaders(token),
  });
  return data.sessions || [];
}

export async function claimHandoff(token: string, sessionId: string): Promise<SessionSummary> {
  return apiFetch(`${API_BASE}/chat/sessions/${sessionId}/claim`, {
    method: "POST",
    headers: buildHeaders(token),
  });
}

export async function humanReply(token: string, sessionId: string, message: string): Promise<void> {
  await apiFetch(`${API_BASE}/chat/sessions/${sessionId}/human-reply`, {
    method: "POST",
    headers: buildHeaders(token, { "Content-Type": "application/json" }),
    body: JSON.stringify({ message }),
  });
}

export async function releaseHandoff(token: string, sessionId: string): Promise<SessionSummary> {
  return apiFetch(`${API_BASE}/chat/sessions/${sessionId}/release`, {
    method: "POST",
    headers: buildHeaders(token),
  });
}

export async function submitFeedback(token: string, messageId: string, rating: "up" | "down"): Promise<void> {
  await apiFetch(`${API_BASE}/chat/messages/${messageId}/feedback`, {
    method: "POST",
    headers: buildHeaders(token, { "Content-Type": "application/json" }),
    body: JSON.stringify({ rating }),
  });
}
