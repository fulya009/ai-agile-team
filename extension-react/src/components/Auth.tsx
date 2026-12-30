import { useState } from "react";
import { authRequest } from "../api";
import type { Auth as AuthData } from "../types";

export function Auth({
  backend,
  onBackendChange,
  onAuth,
}: {
  backend: string;
  onBackendChange: (value: string) => void;
  onAuth: (auth: AuthData) => void;
}) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await authRequest(backend.replace(/\/$/, ""), mode, email.trim(), password);
      onAuth({ token: res.access_token, email: res.email });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <h1>AI Agile Team</h1>
      <p className="sub">{mode === "login" ? "Log in to run and save your agent sessions." : "Create an account to get started."}</p>

      <form onSubmit={submit}>
        <label htmlFor="email">Email</label>
        <input id="email" type="email" value={email}
               onChange={(e) => setEmail(e.target.value)} required autoComplete="username" />

        <label htmlFor="password">Password</label>
        <input id="password" type="password" value={password}
               onChange={(e) => setPassword(e.target.value)} required minLength={6}
               autoComplete={mode === "login" ? "current-password" : "new-password"} />

        {error && <div className="error">{error}</div>}

        <button type="submit" disabled={busy}>
          {busy ? "…" : mode === "login" ? "Log in" : "Register"}
        </button>
      </form>

      <button className="link" onClick={() => { setError(""); setMode(mode === "login" ? "register" : "login"); }}>
        {mode === "login" ? "Need an account? Register" : "Have an account? Log in"}
      </button>

      <details>
        <summary>Backend settings</summary>
        <label htmlFor="backend">Backend URL</label>
        <input id="backend" type="text" value={backend}
               onChange={(e) => onBackendChange(e.target.value)} />
      </details>
    </div>
  );
}
