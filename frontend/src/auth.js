import { api } from "./api";
import { saveSession } from "./session";

/** Opens a private demo sandbox and signs in to it. Calls onSlow if the server takes a while to answer. */
export async function startDemo({ onSlow, slowAfterMs = 4000 } = {}) {
  const timer = onSlow ? setTimeout(onSlow, slowAfterMs) : null;
  try {
    const { data } = await api.post("/auth/demo");
    saveSession(data);
  } finally {
    if (timer) clearTimeout(timer);
  }
}
