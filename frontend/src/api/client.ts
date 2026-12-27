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

export type ExtractionReviewStatus = "pending" | "confirmed" | "rejected" | "unresolved";

export interface ExtractedCandidateFact {
  id?: number | null;
  key: string;
  value: unknown;
  origin: FactOrigin;
  status: FactStatus;
  review_status?: ExtractionReviewStatus;
  evidence: string;
  confidence: "high" | "medium" | "low";
  ambiguity_note: string | null;
  extraction_method?: string | null;
  page_number?: number | null;
  document_id: string | null;
  document_name: string | null;
  created_at?: string | null;
}

export interface ExtractionReviewRequest {
  action: "confirm" | "reject" | "leave_unresolved";
  value?: unknown;
  resolve_conflict?: boolean;
}

export interface ExtractionReviewResponse {
  extraction: ExtractedCandidateFact;
  updated_facts: FactRecord[];
  message: string;
}

export interface UploadedDocumentResponse {
  id: string;
  session_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: "uploaded" | "processed" | "empty" | "ocr_unavailable" | "failed";
  text_preview: string | null;
  error_message: string | null;
  created_at: string;
}

export interface DocumentProcessResponse {
  document: UploadedDocumentResponse;
  extracted_facts: ExtractedCandidateFact[];
  message: string;
}

export interface TextInputResponse {
  session_id: string;
  transcript: string;
  proposed_facts: FactRecord[];
  extracted_facts?: ExtractedCandidateFact[];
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

export interface ChecklistTaskItem extends RequirementItem {
  completed: boolean;
}

export interface ChecklistResponse {
  session_id: string;
  items: ChecklistTaskItem[];
  completed_count: number;
  total_count: number;
}

export interface ActionPlanItem {
  action_id: string;
  title: string;
  reason: string;
  priority: number;
  related_ref: string;
  status: "pending" | "completed";
  next_step: string;
}

export interface AuditEvent {
  session_id: string;
  event: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface HistoryResponse {
  session_id: string;
  events: AuditEvent[];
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

export function submitText(
  sessionId: string,
  text: string,
  origin: "typed" | "speech" = "typed",
): Promise<TextInputResponse> {
  return requestJson<TextInputResponse>(`/sessions/${encodeURIComponent(sessionId)}/text`, {
    method: "POST",
    body: JSON.stringify({ text, origin }),
  });
}

export async function uploadDocument(
  sessionId: string,
  file: File,
): Promise<UploadedDocumentResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${getApiBaseUrl()}/sessions/${encodeURIComponent(sessionId)}/documents`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    let detail = `Upload failed (HTTP ${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // keep default
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as UploadedDocumentResponse;
}

export function listDocuments(sessionId: string): Promise<UploadedDocumentResponse[]> {
  return requestJson<UploadedDocumentResponse[]>(`/sessions/${encodeURIComponent(sessionId)}/documents`);
}

export function processDocument(
  sessionId: string,
  documentId: string,
): Promise<DocumentProcessResponse> {
  return requestJson<DocumentProcessResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/documents/${encodeURIComponent(documentId)}/process`,
    { method: "POST" },
  );
}

export async function deleteDocument(sessionId: string, documentId: string): Promise<void> {
  const res = await fetch(
    `${getApiBaseUrl()}/sessions/${encodeURIComponent(sessionId)}/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" },
  );
  if (!res.ok) {
    throw new ApiError(res.status, `Failed to delete document (HTTP ${res.status})`);
  }
}

export function listFacts(sessionId: string): Promise<FactRecord[]> {
  return requestJson<FactRecord[]>(`/sessions/${encodeURIComponent(sessionId)}/facts`);
}

export function listExtractions(sessionId: string): Promise<ExtractedCandidateFact[]> {
  return requestJson<ExtractedCandidateFact[]>(`/sessions/${encodeURIComponent(sessionId)}/extractions`);
}

export function reviewExtraction(
  sessionId: string,
  extractionId: number,
  payload: ExtractionReviewRequest,
): Promise<ExtractionReviewResponse> {
  return requestJson<ExtractionReviewResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/extractions/${encodeURIComponent(String(extractionId))}/review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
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

export function fetchChecklist(sessionId: string): Promise<ChecklistResponse> {
  return requestJson<ChecklistResponse>(`/sessions/${encodeURIComponent(sessionId)}/checklist`);
}

export function updateChecklistTask(
  sessionId: string,
  requirementId: string,
  completed: boolean,
): Promise<ChecklistResponse> {
  return requestJson<ChecklistResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/checklist/${encodeURIComponent(requirementId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    },
  );
}

export function fetchActionPlan(sessionId: string): Promise<ActionPlanItem[]> {
  return requestJson<ActionPlanItem[]>(`/sessions/${encodeURIComponent(sessionId)}/action-plan`);
}

export function fetchSessionHistory(sessionId: string): Promise<HistoryResponse> {
  return requestJson<HistoryResponse>(`/sessions/${encodeURIComponent(sessionId)}/history`);
}

export async function deleteSession(sessionId: string): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new ApiError(res.status, `Failed to delete session (HTTP ${res.status})`);
  }
}
