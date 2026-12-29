import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';

export interface DemoUser {
  name: 'KisanAI Demo User';
  email: 'demo@kisanai.local';
  accountType: 'Demo';
  role: 'Farmer';
}

const DEMO_STORAGE_KEY = 'kisanai_demo_session_v1';

export const DEMO_USER: DemoUser = {
  name: 'KisanAI Demo User',
  email: 'demo@kisanai.local',
  accountType: 'Demo',
  role: 'Farmer',
};

function checkIsLocalDemoAllowed(): boolean {
  if (typeof window === 'undefined') return true;
  if (import.meta.env.DEV || import.meta.env.MODE === 'test') return true;
  const host = window.location.hostname;
  return host === 'localhost' || host === '127.0.0.1' || host === '[::1]';
}

function readStoredDemoSession(): DemoUser | null {
  if (typeof window === 'undefined' || !checkIsLocalDemoAllowed()) return null;
  try {
    const raw = window.localStorage.getItem(DEMO_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<DemoUser>;
    if (
      parsed.email === DEMO_USER.email &&
      parsed.accountType === 'Demo' &&
      parsed.role === 'Farmer'
    ) {
      return DEMO_USER;
    }
    return null;
  } catch {
    return null;
  }
}

interface DemoAuthContextValue {
  demoUser: DemoUser | null;
  isDemoModeAllowed: boolean;
  loginAsDemo: () => boolean;
  logout: () => void;
}

const DemoAuthContext = createContext<DemoAuthContextValue | null>(null);

export function DemoAuthProvider({ children }: { children: ReactNode }) {
  const isDemoModeAllowed = checkIsLocalDemoAllowed();
  const [demoUser, setDemoUser] = useState<DemoUser | null>(() => readStoredDemoSession());

  const loginAsDemo = useCallback((): boolean => {
    if (!isDemoModeAllowed) return false;
    try {
      window.localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(DEMO_USER));
    } catch {
      // Fallback to in-memory state if storage is blocked.
    }
    setDemoUser(DEMO_USER);
    return true;
  }, [isDemoModeAllowed]);

  const logout = useCallback(() => {
    try {
      window.localStorage.removeItem(DEMO_STORAGE_KEY);
    } catch {
      // Ignore storage cleanup errors.
    }
    setDemoUser(null);
  }, []);

  const value = useMemo(
    () => ({ demoUser, isDemoModeAllowed, loginAsDemo, logout }),
    [demoUser, isDemoModeAllowed, loginAsDemo, logout],
  );

  return <DemoAuthContext.Provider value={value}>{children}</DemoAuthContext.Provider>;
}

export function useDemoAuth(): DemoAuthContextValue {
  const ctx = useContext(DemoAuthContext);
  if (!ctx) {
    throw new Error('useDemoAuth must be used inside DemoAuthProvider.');
  }
  return ctx;
}
