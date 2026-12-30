import type { AgentMessage, Role } from "../types";

const ROLE_LABELS: Record<Role, string> = {
  pm: "PM",
  developer: "Dev",
  tester: "Tester",
  orchestrator: "Team",
  user: "You",
};

function Detail({ type, payload }: { type: string; payload: Record<string, unknown> }) {
  if (type === "spec" && Array.isArray(payload.acceptance_criteria)) {
    return (
      <ul className="detail">
        {(payload.acceptance_criteria as string[]).map((c, i) => (
          <li key={i}>{c}</li>
        ))}
      </ul>
    );
  }
  if (type === "code" && typeof payload.code === "string") {
    return <pre className="detail code">{payload.code}</pre>;
  }
  if (type === "test_result" && typeof payload.raw_output === "string") {
    return <pre className="detail output">{payload.raw_output.slice(-800)}</pre>;
  }
  return null;
}

export function MessageCard({ msg }: { msg: AgentMessage }) {
  const isError = msg.type === "error";
  return (
    <div className={`card role-${msg.sender} ${isError ? "is-error" : ""}`}>
      <div className="card-head">
        <span className={`badge badge-${msg.sender}`}>
          {ROLE_LABELS[msg.sender] ?? msg.sender}
        </span>
        {msg.iteration > 0 && <span className="iter">iteration {msg.iteration}</span>}
      </div>
      <div className="card-body">{msg.summary}</div>
      <Detail type={msg.type} payload={msg.payload} />
    </div>
  );
}
