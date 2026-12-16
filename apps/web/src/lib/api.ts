export interface RoleSession { access_token: string; role: string; facility_id?: string; unit_id?: string; district?: string; }
export function readSession(): RoleSession | null {
  if (typeof window === "undefined") return null;
  try { return JSON.parse(sessionStorage.getItem("prana-session") || "null"); } catch { return null; }
}
export function saveSession(session: RoleSession | null) {
  if (session) sessionStorage.setItem("prana-session", JSON.stringify(session));
  else sessionStorage.removeItem("prana-session");
  window.dispatchEvent(new Event("prana-session"));
}
export async function downloadPdf(path: string) {
  const response = await fetch(`${API_BASE}${path}`, { headers: { Authorization: `Bearer ${readSession()?.access_token || ""}` } });
  if (!response.ok) throw new Error("PDF unavailable for this role");
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement("a"); a.href = url; a.download = "PranaSetu-proof.pdf"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...(readSession() ? { Authorization: `Bearer ${readSession()!.access_token}` } : {}),
      ...(options.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    if (res.status === 401 && !path.includes("demo-session")) saveSession(null);
    const body = await res.json().catch(() => ({detail: `HTTP ${res.status}`}));
    const detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("prana-error", {detail}));
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function getWsUrl(): string {
  if (process.env.NEXT_PUBLIC_WS_URL) return process.env.NEXT_PUBLIC_WS_URL;
  return API_BASE.replace(/^http/, "ws") + "/ws/events";
}
