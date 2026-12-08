import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { authApi, refreshAccess, tokenStore } from '../services/api';
import type { AuthUser } from '../types';

export type LoginOutcome = { mfaToken: string } | null;

interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  /** False until the first silent session restore (cookie refresh) has finished. */
  ready: boolean;
  /** Resolves to { mfaToken } when a second step is required, otherwise null once signed in. */
  login: (username: string, password: string) => Promise<LoginOutcome>;
  verifyMfa: (mfaToken: string, code: string) => Promise<void>;
  logout: () => Promise<void>;
  /** UI hint only - the server enforces every permission. */
  can: (capability: string) => boolean;
  reloadUser: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authed, setAuthed] = useState(false);
  const [ready, setReady] = useState(false);

  const reloadUser = useCallback(async () => {
    try {
      setUser(await authApi.me());
    } catch {
      /* keep what we have */
    }
  }, []);

  // Restore the session after a page reload using the HttpOnly refresh cookie.
  useEffect(() => {
    let alive = true;
    (async () => {
      const access = await refreshAccess();
      if (!alive) return;
      if (access) {
        setAuthed(true);
        await reloadUser();
      }
      if (alive) setReady(true);
    })();
    return () => {
      alive = false;
    };
  }, [reloadUser]);

  useEffect(() => {
    const onForcedLogout = () => {
      tokenStore.clear();
      setAuthed(false);
      setUser(null);
    };
    window.addEventListener('tl:logout', onForcedLogout);
    return () => window.removeEventListener('tl:logout', onForcedLogout);
  }, []);

  const finish = useCallback((access: string, u?: AuthUser) => {
    tokenStore.set(access);
    if (u) setUser(u);
    setAuthed(true);
  }, []);

  const login = useCallback(
    async (username: string, password: string): Promise<LoginOutcome> => {
      const r = await authApi.login(username, password);
      if (r.mfa_required && r.mfa_token) return { mfaToken: r.mfa_token };
      if (!r.access) throw new Error('Unexpected response from the server.');
      finish(r.access, r.user);
      return null;
    },
    [finish],
  );

  const verifyMfa = useCallback(
    async (mfaToken: string, code: string) => {
      const r = await authApi.verifyMfa(mfaToken, code);
      if (!r.access) throw new Error('Unexpected response from the server.');
      finish(r.access, r.user);
    },
    [finish],
  );

  const logout = useCallback(async () => {
    await authApi.logout();
    tokenStore.clear();
    setAuthed(false);
    setUser(null);
  }, []);

  const can = useCallback((cap: string) => !!user?.permissions?.includes(cap), [user]);

  const value = useMemo(
    () => ({ user, isAuthenticated: authed, ready, login, verifyMfa, logout, can, reloadUser }),
    [user, authed, ready, login, verifyMfa, logout, can, reloadUser],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const c = useContext(Ctx);
  if (!c) throw new Error('useAuth must be used inside <AuthProvider>');
  return c;
}
