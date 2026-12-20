import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "../services/api.js";

export default function useAuth() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getToken()));

  const logout = useCallback(() => { setToken(""); setUser(null); }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!getToken()) return;
    api.me().then(setUser).catch(logout).finally(() => setLoading(false));
  }, [logout]);

  const enter = async (call) => {
    const session = await call();
    setToken(session.token);
    setUser(session.user);
  };

  return {
    user, loading, logout,
    login: (email, password) => enter(() => api.login(email, password)),
    register: (email, password) => enter(() => api.register(email, password)),
  };
}
