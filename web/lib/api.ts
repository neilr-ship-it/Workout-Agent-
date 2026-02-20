import { IntegrationStatus, Recommendation, RefreshResponse, Settings } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export async function fetchRecommendation(day = "today"): Promise<Recommendation> {
  const res = await fetch(`${API_BASE}/api/recommendations/today?day=${day}`, { cache: "no-store", credentials: "include" });
  return parse<Recommendation>(res);
}

export async function refreshAll(day = "today"): Promise<RefreshResponse> {
  const res = await fetch(`${API_BASE}/api/refresh-all?day=${day}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include"
  });
  return parse<RefreshResponse>(res);
}

export async function postFeedback(payload: { rating: -1 | 0 | 1; note: string; day: string }): Promise<void> {
  const res = await fetch(`${API_BASE}/api/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: "include"
  });
  await parse(res);
}

export async function fetchSettings(): Promise<Settings> {
  const res = await fetch(`${API_BASE}/api/settings`, { cache: "no-store", credentials: "include" });
  return parse<Settings>(res);
}

export async function updateSettings(payload: Partial<Settings>): Promise<Settings> {
  const res = await fetch(`${API_BASE}/api/settings`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: "include"
  });
  return parse<Settings>(res);
}

export async function fetchIntegrations(): Promise<IntegrationStatus> {
  const res = await fetch(`${API_BASE}/api/integrations/status`, { cache: "no-store", credentials: "include" });
  return parse<IntegrationStatus>(res);
}

export async function authStatus(): Promise<boolean> {
  const res = await fetch(`${API_BASE}/auth/status`, { credentials: "include" });
  if (!res.ok) {
    return false;
  }
  const data = (await res.json()) as { authenticated: boolean };
  return data.authenticated;
}

export async function login(password: string): Promise<void> {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
    credentials: "include"
  });
  await parse(res);
}

export async function logout(): Promise<void> {
  const res = await fetch(`${API_BASE}/auth/logout`, {
    method: "POST",
    credentials: "include"
  });
  await parse(res);
}

export function formatWindow(start: string | null, end: string | null): string {
  if (!start || !end) {
    return "N/A";
  }
  const s = new Date(start).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  const e = new Date(end).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  return `${s} - ${e}`;
}
