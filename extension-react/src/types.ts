export type Role = "pm" | "developer" | "tester" | "orchestrator" | "user";

export interface AgentMessage {
  id: string;
  ts: number;
  sender: Role;
  type: string;
  iteration: number;
  summary: string;
  payload: Record<string, unknown>;
}

export interface RunResult {
  run_id: string;
  feature: string;
  success: boolean;
  iterations: number;
  spec?: unknown;
  final_code?: unknown;
  test_result?: unknown;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  cost_estimated: boolean;
  usage_by_role: Record<string, { input_tokens: number; output_tokens: number; cost_usd: number }>;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  email: string;
}

export interface Auth {
  token: string;
  email: string;
}

export interface RunSummary {
  run_id: string;
  feature: string;
  success: boolean;
  iterations: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  created_at: string;
}
