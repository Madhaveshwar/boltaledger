const inrFmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 0 });
/** paise → "₹1,23,456" (Indian digit grouping). Drops ".00" but keeps real paise. */
export function inr(paise: number, opts: { sign?: boolean } = {}): string {
  const neg = paise < 0; const abs = Math.abs(paise) / 100;
  const body = `₹${inrFmt.format(abs)}`;
  return neg ? `−${body}` : opts.sign && paise > 0 ? `+${body}` : body;
}
export const inrCompact = (paise: number): string => {
  const r = Math.abs(paise) / 100;
  if (r >= 1e7) return `₹${(r / 1e7).toFixed(1)}Cr`;
  if (r >= 1e5) return `₹${(r / 1e5).toFixed(1)}L`;
  if (r >= 1e3) return `₹${(r / 1e3).toFixed(r >= 1e4 ? 0 : 1)}k`;
  return `₹${Math.round(r)}`;
};
export const dateShort = (iso: string | null | undefined) => iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—";
export const dateTime = (iso: string) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", hour12: true });
export const dateLong = (iso: string) => new Date(iso).toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "long", year: "numeric", hour: "numeric", minute: "2-digit", hour12: true });
export function relTime(iso: string | null | undefined): string {
  if (!iso) return "No activity yet";
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now"; if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60); if (h < 24) return `${h} hr ago`;
  const d = Math.round(h / 24); return d === 1 ? "yesterday" : d < 45 ? `${d} days ago` : dateShort(iso);
}
export const initials = (n: string) => n.split(/\s+/).filter(Boolean).slice(0, 2).map((s) => s[0]?.toUpperCase()).join("") || "?";
export const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
export const addDays = (iso: string, n: number) => { const d = new Date(iso + "T00:00:00"); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
export const TXN_LABEL: Record<string, string> = { credit: "Credit given", payment: "Payment received", adjustment: "Adjustment" };
export const STATUS_LABEL: Record<string, string> = { settled: "Settled", pending: "Pending", partial: "Part-paid", overdue: "Overdue", advance: "Advance" };
export const BUSINESS_TYPES: [string, string][] = [["grocery", "Grocery store"], ["kirana", "Kirana / general store"], ["vegetables", "Vegetables & fruits"], ["dairy", "Dairy & milk"], ["tailor", "Tailor"], ["medical", "Medical store"], ["hardware", "Hardware"], ["stationery", "Stationery"], ["tea_stall", "Tea stall / street food"], ["other", "Other"]];
export const LANG_NAME: Record<string, string> = { en: "English", hi: "हिन्दी", te: "తెలుగు" };
/** Rupee string typed by a person → validated number string, or null. */
export function parseRupees(raw: string, allowNegative = false): string | null {
  const s = raw.replace(/[₹,\s]/g, "");
  if (!/^-?\d+(\.\d{1,2})?$/.test(s)) return null;
  const n = Number(s); if (!isFinite(n) || n === 0) return null; if (n < 0 && !allowNegative) return null; if (Math.abs(n) > 10000000) return null;
  return s;
}

/** ISO timestamp → the shop-local calendar day (YYYY-MM-DD) as seen in the browser. */
export const localDay = (iso: string) => { const d = new Date(iso); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
