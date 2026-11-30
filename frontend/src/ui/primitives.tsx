import { useEffect, useRef, useState } from "react";
import { LuEye, LuEyeOff, LuX, LuInbox } from "react-icons/lu";
import { initials, STATUS_LABEL } from "../lib/format";

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(" ");

export function Logo({ light = false, size = 34 }: { light?: boolean; size?: number }) {
  return (
    <span className={cx("logo", light && "logo-light")}>
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
        <rect width="64" height="64" rx="17" fill={light ? "#F7F4EC" : "#0F3D2E"} />
        <path d="M20 17h17a8.5 8.5 0 0 1 0 17H20z" fill="none" stroke={light ? "#0F3D2E" : "#CFEFD9"} strokeWidth="4.2" strokeLinejoin="round" />
        <path d="M20 34h19a8.5 8.5 0 0 1 0 17H20z" fill="none" stroke="#E0A02C" strokeWidth="4.2" strokeLinejoin="round" />
        <path d="M20 14v37" stroke={light ? "#0F3D2E" : "#CFEFD9"} strokeWidth="4.2" strokeLinecap="round" />
      </svg>
      <span className="logo-word">Bolta<b>Ledger</b></span>
    </span>
  );
}

export function Button({ variant = "primary", size = "md", loading, icon, children, className, ...rest }: any) {
  return (
    <button {...rest} disabled={rest.disabled || loading} className={cx("btn", `btn-${variant}`, `btn-${size}`, className)}>
      {loading ? <span className="spinner" aria-hidden /> : icon}
      {children}
    </button>
  );
}

export function Field({ label, error, hint, children, htmlFor }: { label: string; error?: string; hint?: string; children: any; htmlFor?: string }) {
  return (
    <div className={cx("field", error && "has-error")}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {error ? <p className="field-msg err" role="alert">{error}</p> : hint ? <p className="field-msg">{hint}</p> : null}
    </div>
  );
}

export function PasswordInput({ id, value, onChange, autoComplete, placeholder }: any) {
  const [show, setShow] = useState(false);
  return (
    <div className="pw">
      <input id={id} type={show ? "text" : "password"} value={value} onChange={(e: any) => onChange(e.target.value)} autoComplete={autoComplete} placeholder={placeholder} />
      <button type="button" className="pw-toggle" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}>
        {show ? <LuEyeOff /> : <LuEye />}
      </button>
    </div>
  );
}

export function Modal({ title, onClose, children, footer, wide }: { title: string; onClose: () => void; children: any; footer?: any; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector<HTMLElement>("input,select,textarea,button:not(.modal-x)"); first?.focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && ref.current) {
        const f = [...ref.current.querySelectorAll<HTMLElement>("a,button,input,select,textarea,[tabindex]:not([tabindex='-1'])")].filter((x) => !(x as any).disabled);
        if (!f.length) return; const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
      }
    };
    document.addEventListener("keydown", key); document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = ""; prev?.focus(); };
  }, [onClose]);
  return (
    <div className="modal-wrap" onMouseDown={(e: any) => e.target === e.currentTarget && onClose()}>
      <div className={cx("modal", wide && "modal-wide")} role="dialog" aria-modal="true" aria-label={title} ref={ref}>
        <div className="modal-head"><h3>{title}</h3><button className="modal-x icon-btn" onClick={onClose} aria-label="Close"><LuX /></button></div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

export function Empty({ icon, title, text, action }: { icon?: any; title: string; text?: string; action?: any }) {
  return (
    <div className="empty">
      <div className="empty-ico">{icon ?? <LuInbox />}</div>
      <h4>{title}</h4>{text && <p>{text}</p>}{action}
    </div>
  );
}

export const Avatar = ({ name, size = 40 }: { name: string; size?: number }) => {
  const hue = [...name].reduce((a, c) => a + c.charCodeAt(0), 0) % 5;
  return <span className={`avatar av-${hue}`} style={{ width: size, height: size, fontSize: size * 0.38 }} aria-hidden>{initials(name)}</span>;
};
export const StatusPill = ({ status }: { status: string }) => <span className={`pill pill-${status}`}>{STATUS_LABEL[status] ?? status}</span>;
export const DemoTag = () => <span className="demo-tag" title="Sample data you can clear any time in Settings">Sample</span>;
export const Spinner = ({ label = "Loading…", plain }: { label?: string; plain?: boolean }) => plain ? (
  <div className="loading" role="status"><span className="spinner lg" /><span>{label}</span></div>
) : (
  <div className="skel" role="status" aria-label={label}><div className="skel-row">{[0, 1, 2, 3].map((i) => <i key={i} className="sk sk-stat" />)}</div><i className="sk sk-block" /><i className="sk sk-block short" /><span className="sr-only">{label}</span></div>
);
export function ErrorBox({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="errbox" role="alert"><p>{message}</p>{retry && <Button variant="ghost" size="sm" onClick={retry}>Try again</Button>}</div>;
}

export function useAsync<T>(fn: () => Promise<T>, deps: any[]) {
  const [state, set] = useState<{ data: T | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: true });
  const run = () => {
    let alive = true; set((s) => ({ ...s, loading: true, error: null }));
    fn().then((d) => alive && set({ data: d, error: null, loading: false })).catch((e) => alive && set({ data: null, error: e?.message || "Something went wrong.", loading: false }));
    return () => { alive = false; };
  };
  useEffect(run, deps); // eslint-disable-line
  return { ...state, reload: run, setData: (d: T) => set({ data: d, error: null, loading: false }) };
}
