import { useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, token } from "../services/api";

export type User = { id: string; email: string; roles: string[]; permissions: string[] };
type Auth = {
  user: User | null;
  ready: boolean;
  signIn: (path: "/auth/login" | "/auth/register", body: object) => Promise<void>;
  signOut: () => Promise<void>;
  can: (p: string) => boolean;
};
const Ctx = createContext<Auth>(null!);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const cache = useQueryClient();
  useEffect(() => {
    if (!token.get()) return setReady(true);
    api<User>("/auth/me").then(setUser).catch(() => token.set(null)).finally(() => setReady(true));
  }, []);
  const value: Auth = {
    user,
    ready,
    can: (p) => !!user?.permissions.includes(p),
    signIn: async (path, body) => {
      const data = await api(path, "POST", body);
      cache.clear();
      token.set(data.token);
      setUser(data.user);
    },
    signOut: async () => {
      await api("/auth/logout", "POST").catch(() => {});
      token.set(null);
      cache.clear();
      setUser(null);
    },
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
