import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { fetchCurrentAccount, requestAccessToken } from "../api/auth";
import { candidatesApi } from "../api/candidates";
import { onSessionRejected, readStoredAccessToken, storeAccessToken } from "../api/http";
import { recruitersApi } from "../api/recruiters";
import type { Account } from "../api/types";
import { describeError, useNotifications } from "../notifications/NotificationContext";

interface Session {
  account: Account;
  fullName: string;
}

interface AuthApi {
  session: Session | null;
  isRestoring: boolean;
  signIn: (email: string, password: string) => Promise<Session>;
  signOut: () => void;
  refreshProfileName: () => Promise<void>;
}

const AuthContext = createContext<AuthApi | null>(null);

async function loadProfileName(account: Account): Promise<string> {
  try {
    const profile =
      account.role === "recruiter" ? await recruitersApi.get(account.id) : await candidatesApi.get(account.id);
    return profile.fullName;
  } catch {
    return account.email;
  }
}

async function loadSession(): Promise<Session> {
  const account = await fetchCurrentAccount();
  return { account, fullName: await loadProfileName(account) };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const { notify } = useNotifications();
  const [session, setSession] = useState<Session | null>(null);
  const [isRestoring, setIsRestoring] = useState(() => readStoredAccessToken() !== null);

  useEffect(() => {
    if (!readStoredAccessToken()) return;
    loadSession()
      .then(setSession)
      .catch((error) => {
        storeAccessToken(null);
        notify("info", "Stored session could not be restored", describeError(error));
      })
      .finally(() => setIsRestoring(false));
  }, [notify]);

  useEffect(
    () =>
      onSessionRejected((error) => {
        storeAccessToken(null);
        setSession(null);
        notify("error", "Signed out: backend rejected the access token", `${error.code}: ${error.message}`);
      }),
    [notify],
  );

  const signIn = useCallback(async (email: string, password: string) => {
    const token = await requestAccessToken(email, password);
    storeAccessToken(token.access_token);
    try {
      const restored = await loadSession();
      setSession(restored);
      return restored;
    } catch (error) {
      storeAccessToken(null);
      throw error;
    }
  }, []);

  const signOut = useCallback(() => {
    storeAccessToken(null);
    setSession(null);
  }, []);

  const refreshProfileName = useCallback(async () => {
    if (!session) return;
    const fullName = await loadProfileName(session.account);
    setSession({ ...session, fullName });
  }, [session]);

  const value = useMemo(
    () => ({ session, isRestoring, signIn, signOut, refreshProfileName }),
    [session, isRestoring, signIn, signOut, refreshProfileName],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthApi {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

export function useSignedInSession(): Session {
  const { session } = useAuth();
  if (!session) throw new Error("useSignedInSession requires a signed-in user");
  return session;
}
