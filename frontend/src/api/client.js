import axios from "axios";

// The Vite proxy and production reverse proxy keep the session cookie on
// the same site as the page. No bearer credential is exposed to JavaScript.
const configured = import.meta.env.VITE_API_BASE_URL;
const localVite =
  ["localhost", "127.0.0.1"].includes(window.location.hostname) &&
  /^https?:\/\/(?:localhost|127\.0\.0\.1):8000\/api\/v1\/?$/.test(
    configured || "",
  );
const api = axios.create({
  baseURL: !configured || localVite ? "/api/v1" : configured,
  withCredentials: true,
  headers: { "X-Aura-Web": "1" },
});

export function setAccount(user) {
  if (user) api.defaults.headers.common["X-Aura-Account"] = String(user.id);
  else delete api.defaults.headers.common["X-Aura-Account"];
}

export function authMessage(error) {
  const status = error.response?.status;
  if (!status || status >= 500)
    return "AURA couldn't reach your workspace. Check that the API and database are running, then retry.";
  if (status === 429) {
    const seconds = Number(error.response.headers?.["retry-after"] || 300);
    return (
      "Too many attempts. Try again in about " +
      Math.max(1, Math.ceil(seconds / 60)) +
      " min."
    );
  }
  if (status === 401)
    return "Email or password didn't match. Check the spelling and Caps Lock. If you have two older accounts, use the original email capitalization.";
  const detail = error.response?.data?.detail;
  return typeof detail === "string"
    ? detail
    : "Check your details and try again.";
}

export default api;
