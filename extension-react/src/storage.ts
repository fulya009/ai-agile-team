import { DEFAULT_BACKEND, DEFAULT_MODEL } from "./config";
import type { Auth } from "./types";

// Persist in chrome.storage.local, with a localStorage fallback so the panel
// also works in a plain browser tab during `npm run dev`.
const AUTH_KEY = "aiagile_auth";
const SETTINGS_KEY = "aiagile_settings";

export interface Settings {
  backendUrl: string;
  anthropicKey: string; // empty = mock mode (no real AI, no cost)
  model: string;
}

const DEFAULT_SETTINGS: Settings = {
  backendUrl: DEFAULT_BACKEND,
  anthropicKey: "",
  model: DEFAULT_MODEL,
};

async function get<T>(key: string): Promise<T | null> {
  try {
    if (chrome?.storage?.local) {
      const res = await chrome.storage.local.get(key);
      return (res[key] as T) ?? null;
    }
  } catch {
    /* fall through */
  }
  const raw = localStorage.getItem(key);
  return raw ? (JSON.parse(raw) as T) : null;
}

async function set(key: string, value: unknown | null): Promise<void> {
  try {
    if (chrome?.storage?.local) {
      if (value === null) await chrome.storage.local.remove(key);
      else await chrome.storage.local.set({ [key]: value });
      return;
    }
  } catch {
    /* fall through */
  }
  if (value === null) localStorage.removeItem(key);
  else localStorage.setItem(key, JSON.stringify(value));
}

export const loadAuth = () => get<Auth>(AUTH_KEY);
export const saveAuth = (auth: Auth | null) => set(AUTH_KEY, auth);

export async function loadSettings(): Promise<Settings> {
  const saved = await get<Partial<Settings>>(SETTINGS_KEY);
  return { ...DEFAULT_SETTINGS, ...(saved ?? {}) };
}
export const saveSettings = (settings: Settings) => set(SETTINGS_KEY, settings);
