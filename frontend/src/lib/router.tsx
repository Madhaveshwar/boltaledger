import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

interface Nav { path: string; go: (to: string, opts?: { replace?: boolean }) => void }
const Ctx = createContext<Nav>({ path: "/", go: () => {} });
export const useNav = () => useContext(Ctx);

export function Router({ children }: { children: any }) {
  const [path, setPath] = useState(() => location.pathname + location.search);
  useEffect(() => { const on = () => setPath(location.pathname + location.search); addEventListener("popstate", on); return () => removeEventListener("popstate", on); }, []);
  const go = useCallback((to: string, opts?: { replace?: boolean }) => {
    if (to.startsWith("#")) { document.getElementById(to.slice(1))?.scrollIntoView({ behavior: "smooth", block: "start" }); return; }
    const [pathOnly, hash] = to.split("#");
    if (pathOnly !== location.pathname + location.search) { opts?.replace ? history.replaceState(null, "", pathOnly) : history.pushState(null, "", pathOnly); setPath(pathOnly); }
    if (hash) setTimeout(() => document.getElementById(hash)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
    else window.scrollTo({ top: 0 });
  }, []);
  const v = useMemo(() => ({ path, go }), [path, go]);
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}

export function Link({ to, children, className, onClick, ...rest }: any) {
  const { go } = useNav();
  return (
    <a href={to} className={className} {...rest} onClick={(e: any) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
      e.preventDefault(); onClick?.(e); go(to);
    }}>{children}</a>
  );
}
export const pathname = (p: string) => p.split("?")[0];
