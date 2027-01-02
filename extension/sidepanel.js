// Side panel: start a run, then stream the agents' conversation via SSE.

const form = document.getElementById("run-form");
const transcript = document.getElementById("transcript");
const verdict = document.getElementById("verdict");
const runBtn = document.getElementById("run-btn");

const ROLE_LABELS = {
  pm: "PM",
  developer: "Dev",
  tester: "Tester",
  orchestrator: "Team",
  user: "You",
};

const tokenInput = document.getElementById("token");
const apiKeyInput = document.getElementById("apikey");
// Remember the pasted token + key across sessions.
tokenInput.value = localStorage.getItem("aiagile_token") || "";
apiKeyInput.value = localStorage.getItem("aiagile_key") || "";
tokenInput.addEventListener("change", () =>
  localStorage.setItem("aiagile_token", tokenInput.value.trim()),
);
apiKeyInput.addEventListener("change", () =>
  localStorage.setItem("aiagile_key", apiKeyInput.value.trim()),
);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const feature = document.getElementById("feature").value.trim();
  const backend = document.getElementById("backend").value.trim().replace(/\/$/, "");
  const token = tokenInput.value.trim();
  if (!feature) return;
  if (!token) {
    addCard("orchestrator", "error", "No bearer token. Open Backend settings and paste a token.");
    return;
  }

  resetUI();
  setBusy(true);

  try {
    const headers = {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    };
    const apiKey = apiKeyInput.value.trim();
    if (apiKey) headers["X-Anthropic-Key"] = apiKey;

    const res = await fetch(`${backend}/runs`, {
      method: "POST",
      headers,
      body: JSON.stringify({ feature }),
    });
    if (res.status === 401) throw new Error("Unauthorized — check your bearer token.");
    if (!res.ok) throw new Error(`Backend returned ${res.status}`);
    const { run_id } = await res.json();
    streamRun(backend, run_id);
  } catch (err) {
    addCard("orchestrator", "error", `Could not start run: ${err.message}`);
    setBusy(false);
  }
});

function streamRun(backend, runId) {
  const source = new EventSource(`${backend}/runs/${runId}/stream`);

  source.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    addCard(msg.sender, msg.type, msg.summary, msg.payload, msg.iteration);
  };

  source.addEventListener("result", (event) => {
    const result = JSON.parse(event.data);
    showVerdict(result);
  });

  source.addEventListener("end", () => {
    source.close();
    setBusy(false);
  });

  source.onerror = () => {
    source.close();
    setBusy(false);
  };
}

function addCard(sender, type, summary, payload, iteration) {
  const card = document.createElement("div");
  card.className = `card role-${sender} ${type === "error" ? "is-error" : ""}`;

  const head = document.createElement("div");
  head.className = "card-head";
  const badge = document.createElement("span");
  badge.className = `badge badge-${sender}`;
  badge.textContent = ROLE_LABELS[sender] || sender;
  head.appendChild(badge);
  if (iteration) {
    const it = document.createElement("span");
    it.className = "iter";
    it.textContent = `iteration ${iteration}`;
    head.appendChild(it);
  }
  card.appendChild(head);

  const body = document.createElement("div");
  body.className = "card-body";
  body.textContent = summary;
  card.appendChild(body);

  const detail = detailFor(type, payload);
  if (detail) card.appendChild(detail);

  transcript.appendChild(card);
  card.scrollIntoView({ behavior: "smooth", block: "end" });
}

// Expand the structured payload into something readable per message type.
function detailFor(type, payload) {
  if (!payload) return null;

  if (type === "spec" && payload.acceptance_criteria) {
    const ul = document.createElement("ul");
    ul.className = "detail";
    payload.acceptance_criteria.forEach((c) => {
      const li = document.createElement("li");
      li.textContent = c;
      ul.appendChild(li);
    });
    return ul;
  }

  if (type === "code" && payload.code) {
    const pre = document.createElement("pre");
    pre.className = "detail code";
    pre.textContent = payload.code;
    return pre;
  }

  if (type === "test_result" && payload.raw_output) {
    const pre = document.createElement("pre");
    pre.className = "detail output";
    pre.textContent = payload.raw_output.slice(-800);
    return pre;
  }

  return null;
}

function showVerdict(result) {
  verdict.className = result.success ? "ok" : "fail";
  const tokens = (result.input_tokens || 0) + (result.output_tokens || 0);
  const cost = (result.cost_usd || 0).toFixed(4);
  const est = result.cost_estimated ? " (est.)" : "";
  const headline = result.success
    ? `✓ Passed in ${result.iterations} iteration(s)`
    : `✗ Did not converge after ${result.iterations} iteration(s)`;
  verdict.textContent = `${headline} — ${tokens} tokens · $${cost}${est}`;
}

function resetUI() {
  transcript.innerHTML = "";
  verdict.className = "";
  verdict.textContent = "";
}

function setBusy(busy) {
  runBtn.disabled = busy;
  runBtn.textContent = busy ? "Running…" : "Run the team";
}
