const BASE = (import.meta.env.VITE_API_URL ?? "") + "/api";
const KEY = "bi.token";

// sessionStorage: cleared when the tab closes. The app renders no untrusted HTML outside a sandboxed frame.
export const token = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string | null) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY)),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const t = token.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  let res: Response;
  try {
    res = await fetch(BASE + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Cannot reach the server");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const details = body?.error?.details?.map((d: any) => `${d.field}: ${d.message}`).join("; ");
    if (res.status === 401 && t) {
      token.set(null);
      window.location.assign("/");
    }
    throw new ApiError(res.status, [body?.error?.message ?? `Request failed (${res.status})`, details].filter(Boolean).join(" - "));
  }
  return res;
}

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    init.body = JSON.stringify(body);
    init.headers = { "Content-Type": "application/json" };
  }
  return (await (await send(path, init)).json()).data;
}

export async function apiPage<T = any>(path: string): Promise<{ data: T[]; meta: { total: number; limit: number; offset: number } }> {
  return (await send(path)).json();
}

export async function download(path: string, filename: string) {
  const url = URL.createObjectURL(await (await send(path)).blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
