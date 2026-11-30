import { useEffect } from "react";
import { useAuth } from "./lib/auth";
import { pathname, useNav } from "./lib/router";
import { Spinner } from "./ui/primitives";
import { Shell } from "./app/Shell";
import { Landing } from "./pages/Landing";
import { AuthPage } from "./pages/Auth";
import { Onboarding } from "./pages/Onboarding";

export function App() {
  const { path, go } = useNav(); const { ready, profile } = useAuth();
  const p = pathname(path);
  const isApp = p === "/app" || p.startsWith("/app/");
  useEffect(() => {
    if (!ready) return;
    if (isApp && !profile) go("/signin", { replace: true });
    else if (isApp && profile && !profile.onboarded) go("/onboarding", { replace: true });
    else if (p === "/onboarding" && !profile) go("/signin", { replace: true });
    else if (p === "/onboarding" && profile?.onboarded) go("/app", { replace: true });
    else if ((p === "/signin" || p === "/signup") && profile) go(profile.onboarded ? "/app" : "/onboarding", { replace: true });
  }, [ready, profile, p, isApp, go]);
  if (!ready) return <div className="boot"><Spinner plain label="Opening BoltaLedger…" /></div>;
  if (isApp) return profile?.onboarded ? <Shell /> : null;
  if (p === "/signin") return profile ? null : <AuthPage mode="signin" />;
  if (p === "/signup") return profile ? null : <AuthPage mode="signup" />;
  if (p === "/onboarding") return profile && !profile.onboarded ? <Onboarding /> : null;
  if (p === "/") return <Landing />;
  return <div className="boot"><div className="empty"><h4>Page not found</h4><p>That page doesn't exist.</p><a className="btn btn-primary" href="/" onClick={(e) => { e.preventDefault(); go("/"); }}>Go home</a></div></div>;
}
