import { useEffect, useState } from "react";
/** Tiny pub/sub so any page re-fetches after the ledger changes (voice, manual entry, reversal…). */
const EVT = "bolta:ledger";
export const emitLedgerChange = () => window.dispatchEvent(new Event(EVT));
export function useLedgerVersion() {
  const [v, setV] = useState(0);
  useEffect(() => { const f = () => setV((x) => x + 1); window.addEventListener(EVT, f); return () => window.removeEventListener(EVT, f); }, []);
  return v;
}
export function useLocal<T>(key: string, initial: T): [T, (v: T) => void] {
  const [val, setVal] = useState<T>(() => { try { const r = localStorage.getItem(key); return r === null ? initial : JSON.parse(r); } catch { return initial; } });
  return [val, (v: T) => { setVal(v); try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* ignore */ } }];
}
export function useDebounced<T>(value: T, ms = 250): T {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}
