import { useEffect, useRef, useState } from "react";
import { openStream, startRun } from "./api";
import { loadAuth, saveAuth } from "./storage";
import type { AgentMessage, Auth as AuthData, RunResult } from "./types";
import { MessageCard } from "./components/MessageCard";
import { Auth } from "./components/Auth";
import { History } from "./components/History";

const DEFAULT_BACKEND = "http://localhost:8000";

export function SidePanel() {
  const [auth, setAuth] = useState<AuthData | null>(null);
  const [ready, setReady] = useState(false);
  const [backend, setBackend] = useState(DEFAULT_BACKEND);
  const [tab, setTab] = useState<"run" | "history">("run");

  const [feature, setFeature] = useState("a function that checks if a string is a palindrome");
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [result, setResult] = useState<RunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const sourceRef = useRef<EventSource | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  // Restore any saved session on first mount.
  useEffect(() => {
    loadAuth().then((a) => {
      setAuth(a);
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

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = feature.trim();
    if (!trimmed || busy || !auth) return;

    setMessages([]);
    setResult(null);
    setBusy(true);
    const base = backend.trim().replace(/\/$/, "");

    try {
      const runId = await startRun(base, trimmed, auth.token);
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
        {
          id: "err", ts: Date.now(), sender: "orchestrator", type: "error",
          iteration: 0, summary: message, payload: {},
        },
      ]);
      setBusy(false);
    }
  }

  if (!ready) return <div className="muted pad">Loading…</div>;
  if (!auth) return <Auth backend={backend} onBackendChange={setBackend} onAuth={onAuth} />;

  return (
    <div className="app">
      <header>
        <div className="row">
          <h1>AI Agile Team</h1>
          <button className="link small" onClick={logout}>Log out</button>
        </div>
        <p className="sub">{auth.email}</p>
        <div className="tabs">
          <button className={tab === "run" ? "tab active" : "tab"} onClick={() => setTab("run")}>Run</button>
          <button className={tab === "history" ? "tab active" : "tab"} onClick={() => setTab("history")}>History</button>
        </div>
      </header>

      {tab === "history" ? (
        <History backend={backend} token={auth.token} />
      ) : (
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
