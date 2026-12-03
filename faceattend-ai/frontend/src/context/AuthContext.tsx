import React, { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, clearTokens, setTokens } from "@/lib/api";
import type { UserSummary } from "@/types";

interface AuthContextValue {
  user: UserSummary | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserSummary>;
  registerStudent: (payload: {
    full_name: string;
    email: string;
    password: string;
    roll_number: string;
    phone?: string;
    semester?: number;
    section?: string;
  }) => Promise<UserSummary>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(() => {
    const raw = localStorage.getItem("fa_user");
    if (!raw) return null;
    try {
      return JSON.parse(raw) as UserSummary;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const token = localStorage.getItem("fa_access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    apiRequest<UserSummary>("/auth/me")
      .then((me) => {
        setUser(me);
        localStorage.setItem("fa_user", JSON.stringify(me));
      })
      .catch(() => {
        clearTokens();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: UserSummary;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(data.access_token, data.refresh_token);
    localStorage.setItem("fa_user", JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  };

  const registerStudent = async (payload: {
    full_name: string;
    email: string;
    password: string;
    roll_number: string;
    phone?: string;
    semester?: number;
    section?: string;
  }) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: UserSummary;
    }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ ...payload, role: "STUDENT" }),
    });
    setTokens(data.access_token, data.refresh_token);
    localStorage.setItem("fa_user", JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  };

  const logout = () => {
    clearTokens();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, registerStudent, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
