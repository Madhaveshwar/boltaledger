import type { Capabilities, ConfirmResult, Customer, Interpretation, Lang, ReplyLang, Overview, PaymentsOverview, Profile, Reply, Report, Session, Txn } from "./types";

const TOKEN_KEY = "bolta.token";
export class ApiError extends Error {
  status: number; code: string; fields: Record<string, string>;
  constructor(status: number, code: string, message: string, fields: Record<string, string> = {}) {
    super(message); this.status = status; this.code = code; this.fields = fields;
  }
}
let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };
export const getToken = (): string | null => { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } };
export const setToken = (t: string | null) => { try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* private mode */ } };

async function request<T>(method: string, path: string, body?: unknown, opts: { auth?: boolean; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (opts.auth !== false && token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: opts.form ?? (body !== undefined ? JSON.stringify(body) : undefined) });
  } catch {
    throw new ApiError(0, "network", "Can't reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("json") ? await res.json().catch(() => null) : await res.text();
  if (!res.ok) {
    const e = (data as any)?.error || {};
    if (res.status === 401 && opts.auth !== false && e.code !== "bad_credentials") onUnauthorized?.();
    throw new ApiError(res.status, e.code || "error", e.message || "Something went wrong. Please try again.", e.fields || {});
  }
  return data as T;
}
const qs = (o: Record<string, string | number | undefined | null>) => {
  const p = new URLSearchParams();
  Object.entries(o).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, String(v)); });
  const s = p.toString(); return s ? `?${s}` : "";
};

async function download(path: string, fallbackName: string) {
  const token = getToken();
  const res = await fetch(`/api${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, "export_failed", "Couldn't prepare the file. Please try again.");
  const cd = res.headers.get("content-disposition") || "";
  const name = /filename="?([^";]+)"?/.exec(cd)?.[1] || fallbackName;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export const api = {
  capabilities: () => request<Capabilities>("GET", "/capabilities", undefined, { auth: false }),
  signup: (email: string, password: string) => request<Session>("POST", "/auth/signup", { email, password }, { auth: false }),
  login: (email: string, password: string) => request<Session>("POST", "/auth/login", { email, password }, { auth: false }),
  demoLogin: () => request<Session>("POST", "/auth/demo", undefined, { auth: false }),
  logout: () => request<{ ok: true }>("POST", "/auth/logout"),
  me: () => request<{ profile: Profile }>("GET", "/auth/me"),
  changePassword: (current_password: string, new_password: string) => request("POST", "/auth/password", { current_password, new_password }),
  deleteAccount: (password: string) => request("DELETE", "/auth/account", { password }),
  updateProfile: (p: Partial<Profile>) => request<Profile>("PUT", "/profile", p),
  onboard: (p: Record<string, unknown>) => request<Profile>("POST", "/profile/onboarding", p),
  loadSample: () => request("POST", "/sample-data"),
  clearSample: () => request("DELETE", "/sample-data"),

  customers: (q?: string) => request<{ items: Customer[] }>("GET", `/customers${qs({ q })}`),
  customer: (id: number) => request<{ customer: Customer; transactions: { items: Txn[] } }>("GET", `/customers/${id}`),
  createCustomer: (b: { name: string; phone?: string | null; notes?: string | null }) => request<Customer>("POST", "/customers", b),
  updateCustomer: (id: number, b: Partial<{ name: string; phone: string | null; notes: string | null }>) => request<Customer>("PATCH", `/customers/${id}`, b),
  deleteCustomer: (id: number) => request("DELETE", `/customers/${id}?confirm=1`),

  transactions: (f: { q?: string; type?: string; status?: string; customer_id?: number; from?: string; to?: string; limit?: number; offset?: number }) =>
    request<{ items: Txn[]; total: number; limit: number; offset: number; totals: { credit_paise: number; payments_paise: number } }>("GET", `/transactions${qs(f)}`),
  createTxn: (b: { customer_id: number; type: string; amount: string | number; description?: string; occurred_at?: string; idempotency_key?: string; allow_duplicate?: boolean }) =>
    request<{ transaction: Txn; customer: Customer; replayed: boolean }>("POST", "/transactions", b),
  updateTxn: (id: number, b: { type?: string; amount?: string | number; description?: string; occurred_at?: string }) =>
    request<{ transaction: Txn; customer: Customer }>("PATCH", `/transactions/${id}`, b),
  reverseTxn: (id: number, reason?: string) => request<{ transaction: Txn; customer: Customer }>("POST", `/transactions/${id}/reverse`, { reason }),

  overview: () => request<Overview>("GET", "/dashboard/overview"),
  payments: () => request<PaymentsOverview>("GET", "/payments/overview"),
  reminder: (customer_id: number, language: Lang, script: "native" | "roman", tone: "gentle" | "firm") =>
    request<{ text: string; whatsapp_url: string | null; language: string }>("POST", "/payments/reminder", { customer_id, language, script, tone }),
  report: (from?: string, to?: string) => request<Report>("GET", `/reports/summary${qs({ from, to })}`),
  exportCsv: (kind: string, from?: string, to?: string) => download(`/reports/export${qs({ kind, from, to })}`, `boltaledger-${kind}.csv`),
  exportAll: () => download("/export/all", "boltaledger-backup.json"),

  interpret: (text: string, language: ReplyLang, context: Record<string, any> | null, voice_confirm: boolean) =>
    request<Interpretation>("POST", "/voice/interpret", { text, language, context, voice_confirm }),
  confirm: (pending_id: string, allow_duplicate = false) => request<ConfirmResult>("POST", "/voice/confirm", { pending_id, allow_duplicate }),
  cancel: (pending_id: string) => request<{ status: string; reply: Reply }>("POST", "/voice/cancel", { pending_id }),
  /** MP3 from the server (Telugu/Hindi neural voice) for devices that have no matching voice installed. */
  tts: async (text: string, lang: string, rate: number): Promise<Blob> => {
    const token = getToken(); let res: Response;
    try { res = await fetch("/api/voice/tts", { method: "POST", headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: JSON.stringify({ text, lang, rate }) }); }
    catch { throw new ApiError(0, "network", "Can't reach the server."); }
    if (!res.ok) throw new ApiError(res.status, "tts_failed", "Server speech is unavailable.");
    return res.blob();
  },
  transcribe: (blob: Blob, language: string) => {
    const f = new FormData(); f.append("audio", blob, "speech.webm"); f.append("language", language);
    return request<{ text: string }>("POST", "/voice/transcribe", undefined, { form: f });
  },

  demoInterpret: (text: string, language: ReplyLang, log: unknown[], context: Record<string, any> | null) =>
    request<Interpretation>("POST", "/public/demo/interpret", { text, language, log, context }, { auth: false }),
  demoConfirm: (summary: Record<string, any>, language: ReplyLang, log: unknown[]) =>
    request<ConfirmResult>("POST", "/public/demo/confirm", { summary, language, log }, { auth: false }),
  demoCustomers: () => request<{ customers: { id: number; name: string; balance_paise: number; status: string }[] }>("GET", "/public/demo/customers", undefined, { auth: false }),
};
