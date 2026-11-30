import { createContext, useCallback, useContext, useState } from "react";
import { LuCheck, LuCircleAlert, LuX } from "react-icons/lu";

interface T { id: number; kind: "ok" | "err"; text: string }
const Ctx = createContext<{ ok: (t: string) => void; err: (t: string) => void }>({ ok: () => {}, err: () => {} });
export const useToast = () => useContext(Ctx);
let n = 0;
export function ToastProvider({ children }: { children: any }) {
  const [items, setItems] = useState<T[]>([]);
  const push = useCallback((kind: T["kind"], text: string) => {
    const id = ++n; setItems((s) => [...s.slice(-3), { id, kind, text }]);
    setTimeout(() => setItems((s) => s.filter((x) => x.id !== id)), kind === "err" ? 6000 : 3500);
  }, []);
  return (
    <Ctx.Provider value={{ ok: (t: string) => push("ok", t), err: (t: string) => push("err", t) }}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast toast-${t.kind}`}>
            {t.kind === "ok" ? <LuCheck /> : <LuCircleAlert />}<span>{t.text}</span>
            <button aria-label="Dismiss" onClick={() => setItems((s) => s.filter((x) => x.id !== t.id))}><LuX /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
