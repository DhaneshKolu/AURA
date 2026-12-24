import { createContext, useContext, useEffect, useState } from "react";
import api, { setAccount } from "../api/client";

const AuthContext = createContext(null);
const timeout = 12000;
function announce() {
  // This event carries no credentials. It clears stale views in other tabs.
  try {
    localStorage.setItem("aura_session_event", String(Date.now()));
  } catch {
    /* storage may be disabled */
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [offline, setOffline] = useState(false);
  const [notice, setNotice] = useState("");
  const [logoutFailed, setLogoutFailed] = useState(false);

  function apply(next, message = "") {
    setAccount(next);
    setUser(next);
    setNotice(message);
    setOffline(false);
    setLogoutFailed(false);
    setLoading(false);
  }

  useEffect(() => {
    try {
      localStorage.removeItem("aura_access_token");
    } catch {
      /* old installs */
    }
    const controller = new AbortController();
    function changed(event) {
      if (event.key === "aura_session_event") window.location.reload();
    }
    function restored(event) {
      if (event.persisted) window.location.reload();
    }
    window.addEventListener("storage", changed);
    window.addEventListener("pageshow", restored);
    const id = api.interceptors.response.use(undefined, (error) => {
      const sent = error.config?.headers?.["X-Aura-Account"];
      if (
        error.response?.status === 401 &&
        sent &&
        sent === api.defaults.headers.common["X-Aura-Account"] &&
        !error.config.url.startsWith("/auth/session")
      ) {
        apply(
          null,
          "Your session ended. Sign in again to reopen your saved workspace.",
        );
      }
      return Promise.reject(error);
    });
    api
      .get("/auth/me", { signal: controller.signal, timeout })
      .then(({ data }) => {
        if (!controller.signal.aborted) apply(data);
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        if (error.response?.status === 401) apply(null);
        else {
          setOffline(true);
          setLoading(false);
        }
      });
    return () => {
      controller.abort();
      api.interceptors.response.eject(id);
      window.removeEventListener("storage", changed);
      window.removeEventListener("pageshow", restored);
    };
  }, []);

  async function login(email, password, remember) {
    const { data } = await api.post(
      "/auth/session",
      { email: email.trim(), password, remember },
      { timeout },
    );
    // Verify cookie delivery before showing a successful sign-in.
    const check = await api.get("/auth/me", {
      timeout,
      validateStatus: (s) => s === 200 || s === 401,
    });
    if (check.status !== 200 || check.data.id !== data.id)
      throw new Error("Session unavailable");
    apply(check.data);
    announce();
  }
  async function register(email, password) {
    const { data } = await api.post(
      "/auth/register",
      { email: email.trim(), password },
      { timeout },
    );
    return data;
  }
  async function logout() {
    try {
      await api.post("/auth/logout", null, { timeout });
    } catch (error) {
      if (error.response?.status !== 401) {
        setLogoutFailed(true);
        return;
      }
    }
    apply(null, "Signed out. Your workspace is saved.");
    announce();
  }
  async function changePassword(current, newPassword) {
    await api.post(
      "/auth/password",
      { current_password: current, new_password: newPassword },
      { timeout },
    );
    apply(null, "Password updated. Sign in again on each device.");
    announce();
  }
  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        notice,
        offline,
        login,
        register,
        logout,
        changePassword,
      }}
    >
      {logoutFailed && (
        <div
          className="fixed inset-0 z-[999] grid place-items-center bg-[#090916] p-6 text-white"
          role="alert"
        >
          <div>
            Sign-out could not be confirmed. Check the connection and retry.
            <button className="ml-3 underline" onClick={logout}>
              Retry sign out
            </button>
          </div>
        </div>
      )}
      {children}
    </AuthContext.Provider>
  );
}
export function useAuth() {
  return useContext(AuthContext);
}
