import type { Auth } from "./types";

// Persist the logged-in session in chrome.storage.local, with a localStorage
// fallback so the panel also works in a plain browser tab during `npm run dev`.
const KEY = "aiagile_auth";

export async function loadAuth(): Promise<Auth | null> {
  try {
    if (chrome?.storage?.local) {
      const res = await chrome.storage.local.get(KEY);
      return (res[KEY] as Auth) ?? null;
    }
  } catch {
    /* fall through */
  }
  const raw = localStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as Auth) : null;
}

export async function saveAuth(auth: Auth | null): Promise<void> {
  try {
    if (chrome?.storage?.local) {
      if (auth) await chrome.storage.local.set({ [KEY]: auth });
      else await chrome.storage.local.remove(KEY);
      return;
    }
  } catch {
    /* fall through */
  }
  if (auth) localStorage.setItem(KEY, JSON.stringify(auth));
  else localStorage.removeItem(KEY);
}
