import { useEffect, useRef, useState } from "react";
import { openStream, startRun } from "./api";
import { loadAuth, loadSettings, saveAuth, saveSettings, type Settings as SettingsData } from "./storage";
import type { AgentMessage, Auth as AuthData, RunResult } from "./types";
import { MessageCard } from "./components/MessageCard";
import { Auth } from "./components/Auth";
import { History } from "./components/History";
import { Settings } from "./components/Settings";

type Tab = "run" | "history" | "settings";

export function SidePanel() {
  const [auth, setAuth] = useState<AuthData | null>(null);
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState<Tab>("run");

  const [feature, setFeature] = useState("a function that checks if a string is a palindrome");
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [result, setResult] = useState<RunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const sourceRef = useRef<EventSource | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    Promise.all([loadAuth(), loadSettings()]).then(([a, s]) => {
      setAuth(a);
      setSettings(s);
      setReady(true);
    });
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, result]);

  useEffect(() => () => sourceRef.current?.close(), []);

  function onAuth(a: AuthData) {
    setAuth(a);
    saveAuth(a);
  }

  function logout() {
    setAuth(null);
    saveAuth(null);
    setMessages([]);
    setResult(null);
  }

  function updateSettings(s: SettingsData) {
    setSettings(s);
    saveSettings(s);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = feature.trim();
    if (!trimmed || busy || !auth || !settings) return;

    setMessages([]);
    setResult(null);
    setBusy(true);
    const base = settings.backendUrl.replace(/\/$/, "");

    try {
      const runId = await startRun(base, trimmed, auth.token, settings.anthropicKey, settings.model);
      sourceRef.current = openStream(base, runId, {
        onMessage: (msg) => setMessages((prev) => [...prev, msg]),
        onResult: (res) => setResult(res),
        onEnd: () => setBusy(false),
        onError: () => setBusy(false),
      });
    } catch (err) {
      const message = (err as Error).message;
      if (message.includes("log in again")) logout();
      setMessages([
        { id: "err", ts: Date.now(), sender: "orchestrator", type: "error",
          iteration: 0, summary: message, payload: {} },
      ]);
      setBusy(false);
    }
  }

  if (!ready || !settings) return <div className="muted pad">Loading…</div>;
  if (!auth) {
    return (
      <Auth
        backend={settings.backendUrl}
        onBackendChange={(backendUrl) => updateSettings({ ...settings, backendUrl })}
        onAuth={onAuth}
      />
    );
  }

  const mode = settings.anthropicKey ? "real model" : "free demo";

  return (
    <div className="app">
      <header>
        <div className="row">
          <h1>AI Agile Team</h1>
          <button className="link small" onClick={logout}>Log out</button>
        </div>
        <p className="sub">{auth.email} · {mode}</p>
        <div className="tabs">
          <button className={tab === "run" ? "tab active" : "tab"} onClick={() => setTab("run")}>Run</button>
          <button className={tab === "history" ? "tab active" : "tab"} onClick={() => setTab("history")}>History</button>
          <button className={tab === "settings" ? "tab active" : "tab"} onClick={() => setTab("settings")}>Settings</button>
        </div>
      </header>

      {tab === "history" && <History backend={settings.backendUrl} token={auth.token} />}
      {tab === "settings" && <Settings settings={settings} onSave={updateSettings} />}
      {tab === "run" && (
        <>
          <form onSubmit={handleSubmit}>
            <label htmlFor="feature">Feature request</label>
            <input id="feature" type="text" value={feature}
                   onChange={(e) => setFeature(e.target.value)} required />
            <button type="submit" disabled={busy}>
              {busy ? "Running…" : "Run the team"}
            </button>
          </form>

          <section className="transcript" aria-live="polite">
            {messages.map((msg) => (
              <MessageCard key={msg.id} msg={msg} />
            ))}
            <div ref={bottomRef} />
          </section>

          {result && (
            <footer className={result.success ? "ok" : "fail"}>
              <div>
                {result.success
                  ? `✓ Passed in ${result.iterations} iteration(s)`
                  : `✗ Did not converge after ${result.iterations} iteration(s)`}
              </div>
              <div className="usage">
                {result.input_tokens + result.output_tokens} tokens · $
                {result.cost_usd.toFixed(4)}
                {result.cost_estimated ? " (est.)" : ""}
              </div>
            </footer>
          )}
        </>
      )}
    </div>
  );
}
