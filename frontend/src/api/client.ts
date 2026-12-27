/**
 * Typed API client matching backend/app/models.py and backend/app/routes.py.
 * Do not add endpoints or mock regulatory decisions here.
 */

export type Pathway =
  | "REGISTRATION"
  | "STATE"
  | "CENTRAL"
  | "NEEDS_CLARIFICATION"
  | "ESCALATE";

export type RequirementStatus =
  | "applicable"
  | "conditional"
  | "inapplicable"
  | "unresolved";

export type FactOrigin = "speech" | "typed" | "ocr";
export type FactStatus = "proposed" | "confirmed" | "conflicting";
export type SessionState =
  | "COLLECT"
  | "CONFIRM"
  | "EVALUATE"
  | "CLARIFY"
  | "CHECKLIST"
  | "DRAFT"
  | "ESCALATE";

export type BusinessActivity =
  | "general_manufacturing"
  | "grain_cereal_pulse_milling"
  | "dairy"
  | "meat_processing"
  | "edible_oil"
  | "street_vendor"
  | "novel_or_nutraceutical"
  | "non_food"
  | "unclear";

export type SupportedLanguage = "en" | "hi" | "mixed";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface SessionResponse {
  id: string;
  language: SupportedLanguage;
  state: SessionState;
  rule_version: string;
  created_at: string;
}

export interface FactRecord {
  key: string;
  value: unknown;
  origin: FactOrigin;
  status: FactStatus;
}

export interface FactUpdateItem {
  key: string;
  value: unknown;
  origin?: FactOrigin;
  status?: FactStatus;
}

export interface TextInputResponse {
  session_id: string;
  transcript: string;
  proposed_facts: FactRecord[];
  state: SessionState;
  message: string;
}

export interface SourceReference {
  source_id: string;
  title: string;
  official_url: string | null;
  effective_date: string | null;
  clause: string;
  text: string | null;
}

export interface RequirementItem {
  requirement_id: string;
  label: string;
  status: RequirementStatus;
  reason: string;
  source_id: string;
  rule_id: string;
}

export interface EvaluationDiff {
  previous_pathway: Pathway | null;
  new_pathway: Pathway;
  changed: boolean;
  reason: string | null;
}

export interface EvaluationResult {
  pathway: Pathway;
  verdict_decided: boolean;
  rule_version: string;
  matched_rule_ids: string[];
  source_ids: string[];
  sources: SourceReference[];
  reason: string;
  next_question: string | null;
  unresolved_questions: string[];
  notes: string[];
  requirements: RequirementItem[];
  diff: EvaluationDiff | null;
  guidance_disclaimer: string;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const DEFAULT_API_BASE = "http://localhost:8000";

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return (configured ?? DEFAULT_API_BASE).replace(/\/+$/, "");
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `Request failed (HTTP ${res.status})`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length > 0) {
        const first = body.detail[0] as { msg?: string };
        if (first?.msg) detail = first.msg;
      }
    } catch {
      // keep default HTTP status message
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", { signal });
}

export function createSession(language: SupportedLanguage = "en"): Promise<SessionResponse> {
  return requestJson<SessionResponse>("/sessions", {
    method: "POST",
    body: JSON.stringify({ language }),
  });
}

export function submitText(sessionId: string, text: string): Promise<TextInputResponse> {
  return requestJson<TextInputResponse>(`/sessions/${encodeURIComponent(sessionId)}/text`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export function patchFacts(sessionId: string, facts: FactUpdateItem[]): Promise<FactRecord[]> {
  return requestJson<FactRecord[]>(`/sessions/${encodeURIComponent(sessionId)}/facts`, {
    method: "PATCH",
    body: JSON.stringify({ facts }),
  });
}

export function evaluateSession(sessionId: string): Promise<EvaluationResult> {
  return requestJson<EvaluationResult>(`/sessions/${encodeURIComponent(sessionId)}/evaluate`, {
    method: "POST",
  });
}

export async function deleteSession(sessionId: string): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new ApiError(res.status, `Failed to delete session (HTTP ${res.status})`);
  }
}
