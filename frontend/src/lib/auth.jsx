import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!getToken()) return setReady(true);
    api("/auth/me")
      .then((r) => setUser(r.data))
      .catch(() => logout())
      .finally(() => setReady(true));
  }, [logout]);

  const signIn = async (path, body) => {
    const r = await api(path, { method: "POST", body });
    setToken(r.data.token);
    setUser(r.data.user);
    return r.data.user;
  };

  return (
    <AuthContext.Provider value={{ user, ready, logout,
      login: (email, password) => signIn("/auth/login", { email, password }),
      register: (name, email, password) => signIn("/auth/register", { name, email, password }) }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
