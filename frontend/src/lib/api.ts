const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const WS_BASE = process.env.NEXT_PUBLIC_WS_URL || "ws://127.0.0.1:8000";

const TOKEN_KEY = "roblox_ai_studio_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function mediaUrl(path: string): string {
  const token = getToken();
  const sep = path.includes("?") ? "&" : "?";
  return `${API_BASE}${path}${token ? `${sep}token=${encodeURIComponent(token)}` : ""}`;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      detail = (await resp.text()) || detail;
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

export function connectEventsWS(
  onEvent: (event: string, data: Record<string, unknown>) => void
): WebSocket | null {
  const token = getToken();
  if (!token || typeof window === "undefined") return null;
  const ws = new WebSocket(`${WS_BASE}/ws/events?token=${encodeURIComponent(token)}`);
  ws.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data);
      if (parsed.event) {
        onEvent(parsed.event, parsed.data || {});
      }
    } catch {
      // ignore non-json
    }
  };
  return ws;
}
