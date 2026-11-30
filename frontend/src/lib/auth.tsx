import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";
import type { Capabilities, Profile, Session } from "./types";

interface AuthState {
  ready: boolean; profile: Profile | null; caps: Capabilities | null;
  adopt: (s: Session) => void; setProfile: (p: Profile) => void; signOut: () => Promise<void>; refreshProfile: () => Promise<void>;
}
const Ctx = createContext<AuthState>(null as any);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: any }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [ready, setReady] = useState(false);

  const clear = useCallback(() => { setToken(null); setProfile(null); }, []);
  useEffect(() => { setUnauthorizedHandler(clear); }, [clear]);
  useEffect(() => {
    let alive = true;
    api.capabilities().then((c) => alive && setCaps(c)).catch(() => {});
    (async () => {
      if (getToken()) { try { const r = await api.me(); if (alive) setProfile(r.profile); } catch { if (alive) clear(); } }
      if (alive) setReady(true);
    })();
    return () => { alive = false; };
  }, [clear]);

  const adopt = useCallback((s: Session) => { setToken(s.token); setProfile(s.profile); }, []);
  const signOut = useCallback(async () => { try { await api.logout(); } catch { /* token may already be invalid */ } clear(); }, [clear]);
  const refreshProfile = useCallback(async () => { const r = await api.me(); setProfile(r.profile); }, []);
  return <Ctx.Provider value={{ ready, profile, caps, adopt, setProfile, signOut, refreshProfile }}>{children}</Ctx.Provider>;
}
