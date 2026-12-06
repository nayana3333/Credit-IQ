import { api, setAuthToken } from "./api";

export function storeSession(data) {
  localStorage.setItem("token", data.access_token);
  localStorage.setItem("user_email", data.user.email);
  localStorage.setItem("user", JSON.stringify(data.user));
  setAuthToken(data.access_token);
  window.dispatchEvent(new Event("auth-changed"));
}

/** Opens a private demo sandbox and signs in to it. Calls onSlow if the server takes a while to answer. */
export async function startDemo({ onSlow, slowAfterMs = 4000 } = {}) {
  const timer = onSlow ? setTimeout(onSlow, slowAfterMs) : null;
  try {
    const { data } = await api.post("/auth/demo");
    storeSession(data);
  } finally {
    if (timer) clearTimeout(timer);
  }
}
