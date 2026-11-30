"use client";

import { createContext, useContext, useEffect, useState } from "react";
import {
  clearSession,
  getStoredUser,
  getValidAccessToken,
  LocalAuthUser,
  startFirebaseTokenSync,
} from "@/lib/auth";
import { isFirebaseConfigured } from "@/lib/firebase";

interface AuthContextValue {
  user: LocalAuthUser | null;
  loading: boolean;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<LocalAuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function init() {
      if (isFirebaseConfigured()) {
        startFirebaseTokenSync();
        await getValidAccessToken(false);
      }
      if (active) {
        setUser(getStoredUser());
        setLoading(false);
      }
    }

    void init();

    const handleAuthChanged = () => {
      if (active) {
        setUser(getStoredUser());
      }
    };
    window.addEventListener("rv-auth-changed", handleAuthChanged);
    return () => {
      active = false;
      window.removeEventListener("rv-auth-changed", handleAuthChanged);
    };
  }, []);

  async function logout() {
    await clearSession();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
