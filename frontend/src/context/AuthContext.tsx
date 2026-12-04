import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { apiClient, getStoredToken, setStoredToken } from "../services/api";
import type { TokenResponse, User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name?: string;
  }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadCurrentUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const response = await apiClient.get<User>("/auth/me");
      setUser(response.data);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCurrentUser();
  }, [loadCurrentUser]);

  const login = async (email: string, password: string) => {
    const response = await apiClient.post<TokenResponse>("/auth/login", { email, password });
    setStoredToken(response.data.access_token);
    setUser(response.data.user);
  };

  const register = async (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name?: string;
  }) => {
    const response = await apiClient.post<TokenResponse>("/auth/register", payload);
    setStoredToken(response.data.access_token);
    setUser(response.data.user);
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
