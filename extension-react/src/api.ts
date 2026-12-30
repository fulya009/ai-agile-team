import type { AgentMessage, RunResult, RunSummary, TokenResponse } from "./types";

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    return (data.detail as string) ?? `Error ${res.status}`;
  } catch {
    return `Error ${res.status}`;
  }
}

/** Register or log in. `mode` is "register" or "login". */
export async function authRequest(
  backend: string,
  mode: "register" | "login",
  email: string,
  password: string,
): Promise<TokenResponse> {
  const res = await fetch(`${backend}/auth/${mode}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as TokenResponse;
}

/** Start a run (requires auth) and return its id. */
export async function startRun(
  backend: string,
  feature: string,
  token: string,
): Promise<string> {
  const res = await fetch(`${backend}/runs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ feature }),
  });
  if (res.status === 401) throw new Error("Session expired — please log in again.");
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { run_id: string };
  return data.run_id;
}

/** Fetch the current user's run history. */
export async function getHistory(
  backend: string,
  token: string,
): Promise<RunSummary[]> {
  const res = await fetch(`${backend}/runs`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as RunSummary[];
}

export interface StreamHandlers {
  onMessage: (msg: AgentMessage) => void;
  onResult: (result: RunResult) => void;
  onEnd: () => void;
  onError: (err: Event) => void;
}

/**
 * Open the SSE stream for a run. The run_id itself is the capability — no token
 * is needed here, because EventSource cannot send an Authorization header.
 */
export function openStream(
  backend: string,
  runId: string,
  handlers: StreamHandlers,
): EventSource {
  const source = new EventSource(`${backend}/runs/${runId}/stream`);

  source.onmessage = (event) => {
    handlers.onMessage(JSON.parse(event.data) as AgentMessage);
  };
  source.addEventListener("result", (event) => {
    handlers.onResult(JSON.parse((event as MessageEvent).data) as RunResult);
  });
  source.addEventListener("end", () => {
    source.close();
    handlers.onEnd();
  });
  source.onerror = (err) => {
    source.close();
    handlers.onError(err);
  };

  return source;
}
