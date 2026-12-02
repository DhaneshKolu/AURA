import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import api from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("aura_access_token");

    if (!token) {
      setLoading(false);
      return;
    }

    fetchCurrentUser();
  }, []);

  const fetchCurrentUser = async () => {
    try {
      const response = await api.get("/auth/me");

      setUser(response.data);
    } catch (error) {
      localStorage.removeItem("aura_access_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  const login = async (email, password) => {
    const response = await api.post("/auth/login", {
      email,
      password,
    });

    const { access_token } = response.data;

    localStorage.setItem(
      "aura_access_token",
      access_token
    );

    await fetchCurrentUser();

    return response.data;
  };

  const register = async (email, password) => {
    const response = await api.post("/auth/register", {
      email,
      password,
    });

    return response.data;
  };

  const logout = () => {
    localStorage.removeItem("aura_access_token");
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}