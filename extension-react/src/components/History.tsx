import { useEffect, useState } from "react";
import { getHistory } from "../api";
import type { RunSummary } from "../types";

export function History({ backend, token }: { backend: string; token: string }) {
  const [rows, setRows] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getHistory(backend.replace(/\/$/, ""), token)
      .then(setRows)
      .catch((err) => setError((err as Error).message));
  }, [backend, token]);

  if (error) return <div className="error pad">{error}</div>;
  if (rows === null) return <div className="muted pad">Loading…</div>;
  if (rows.length === 0) return <div className="muted pad">No runs yet. Run the team to see history here.</div>;

  return (
    <div className="history">
      {rows.map((r) => (
        <div key={r.run_id} className="hist-row">
          <div className="hist-top">
            <span className={`dot ${r.success ? "ok" : "fail"}`} />
            <span className="hist-feature">{r.feature}</span>
          </div>
          <div className="hist-meta">
            {r.iterations} iter · {r.input_tokens + r.output_tokens} tokens · ${r.cost_usd.toFixed(4)}
            {" · "}
            {new Date(r.created_at).toLocaleString()}
          </div>
        </div>
      ))}
    </div>
  );
}
