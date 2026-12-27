import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App, { reconcileProposedFacts } from "./App";
import { FactRecord } from "./api/client";

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("reconcileProposedFacts (M-01)", () => {
  it("keeps unchanged confirmed facts, adds new ones, updates proposed, and flags confirmed changes as conflicting", () => {
    const existing: FactRecord[] = [
      { key: "annual_turnover_inr", value: 12000000, origin: "typed", status: "confirmed" },
      { key: "business_activity", value: "general_manufacturing", origin: "typed", status: "confirmed" },
      { key: "daily_capacity_mt", value: 0.5, origin: "typed", status: "proposed" },
    ];
    const incoming: FactRecord[] = [
      // Unchanged confirmed -> stays confirmed
      { key: "business_activity", value: "general_manufacturing", origin: "typed", status: "proposed" },
      // Changed confirmed -> becomes conflicting
      { key: "annual_turnover_inr", value: 25000000, origin: "typed", status: "proposed" },
      // Changed proposed -> new proposed value wins
      { key: "daily_capacity_mt", value: 1.2, origin: "typed", status: "proposed" },
      // Brand new key -> added as proposed
      { key: "multi_state_operation", value: true, origin: "typed", status: "proposed" },
    ];

    const reconciled = reconcileProposedFacts(existing, incoming);
    const byKey = new Map(reconciled.map((f) => [f.key, f]));

    expect(byKey.get("business_activity")?.status).toBe("confirmed");
    expect(byKey.get("annual_turnover_inr")?.status).toBe("conflicting");
    expect(byKey.get("annual_turnover_inr")?.value).toBe(25000000);
    expect(byKey.get("daily_capacity_mt")?.status).toBe("proposed");
    expect(byKey.get("daily_capacity_mt")?.value).toBe(1.2);
    expect(byKey.get("multi_state_operation")?.status).toBe("proposed");
    expect(byKey.get("multi_state_operation")?.value).toBe(true);
  });
});

describe("NiyamSetu Frontend Journey", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders landing page and navigates to intake screen", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" }),
    );

    render(<App />);
    expect(screen.getByText(/Know the rule\./i)).toBeInTheDocument();
    expect(screen.getByText(/^Sample$/i)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/API ready/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    expect(screen.getByText(/Tell us about your food business/i)).toBeInTheDocument();
  });

  it("does not mark API offline on HTTP 422 or 500, marks offline on network error, and recovers (H-01)", async () => {
    let textCall = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s1", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s1/text")) {
        textCall += 1;
        if (textCall === 1) {
          return mockJsonResponse({ detail: "Text invalid" }, 422);
        }
        if (textCall === 2) {
          return mockJsonResponse({ detail: "Internal error" }, 500);
        }
        if (textCall === 3) {
          throw new TypeError("Failed to fetch");
        }
        return mockJsonResponse({
          session_id: "s1",
          transcript: "Snacks unit turnover 1 crore",
          proposed_facts: [],
          state: "COLLECT",
          message: "No structured facts detected yet.",
        });
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    await waitFor(() => expect(screen.getByText(/API ready/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));

    fireEvent.change(screen.getByLabelText(/Business description/i), {
      target: { value: "Snacks turnover test" },
    });

    // 422 -> shows error, NOT offline banner
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByText(/Text invalid/i)).toBeInTheDocument());
    expect(screen.queryByText(/backend API appears offline/i)).not.toBeInTheDocument();

    // 500 -> shows error, NOT offline banner
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByText(/Internal error/i)).toBeInTheDocument());
    expect(screen.queryByText(/backend API appears offline/i)).not.toBeInTheDocument();

    // Network failure -> shows offline banner
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByText(/backend API appears offline/i)).toBeInTheDocument());

    // Recovery with empty proposed_facts -> navigates cleanly and clears offline banner
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByText(/Review and confirm your facts/i)).toBeInTheDocument());
    expect(screen.queryByText(/backend API appears offline/i)).not.toBeInTheDocument();
  });

  it("sends explicit null values when clearing turnover and capacity (H-02)", async () => {
    let patchedBody: { facts: Array<{ key: string; value: unknown; status: string }> } | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s2", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s2/text")) {
        return mockJsonResponse({
          session_id: "s2",
          transcript: "Snacks turnover 1.2 crore 0.5 MT/day",
          proposed_facts: [
            { key: "annual_turnover_inr", value: 12000000, origin: "typed", status: "proposed" },
            { key: "daily_capacity_mt", value: 0.5, origin: "typed", status: "proposed" },
            { key: "business_activity", value: "general_manufacturing", origin: "typed", status: "proposed" },
          ],
          state: "CONFIRM",
          message: "Review facts",
        });
      }
      if (target.endsWith("/sessions/s2/facts")) {
        patchedBody = JSON.parse(String(init?.body)) as typeof patchedBody;
        return mockJsonResponse(patchedBody?.facts ?? []);
      }
      if (target.endsWith("/sessions/s2/evaluate")) {
        return mockJsonResponse({
          pathway: "NEEDS_CLARIFICATION",
          verdict_decided: false,
          rule_version: "2026.04.01-v1",
          matched_rule_ids: [],
          source_ids: ["SRC-003"],
          sources: [],
          reason: "Confirmed annual turnover is required.",
          next_question: "What is your expected or actual annual turnover in INR?",
          unresolved_questions: [],
          notes: [],
          requirements: [],
          diff: {
            previous_pathway: "REGISTRATION",
            new_pathway: "NEEDS_CLARIFICATION",
            changed: true,
            reason: "Pathway changed from REGISTRATION to NEEDS_CLARIFICATION.",
          },
          guidance_disclaimer: "Readiness guidance only, not an approval.",
        });
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    fireEvent.change(screen.getByLabelText(/Business description/i), {
      target: { value: "Snacks turnover 1.2 crore 0.5 MT/day" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));

    await waitFor(() => expect(screen.getByLabelText(/Annual turnover/i)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText(/Annual turnover/i), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText(/Installed daily capacity/i), { target: { value: "" } });
    fireEvent.click(screen.getByLabelText(/I confirm these facts are accurate/i));
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));

    await waitFor(() => expect(screen.getByText(/NEEDS CLARIFICATION/i)).toBeInTheDocument());
    expect(screen.getByText(/What is your expected or actual annual turnover/i)).toBeInTheDocument();
    expect(screen.getByText(/What changed:/i)).toBeInTheDocument();

    const turnoverUpdate = patchedBody!.facts.find((f) => f.key === "annual_turnover_inr");
    const capUpdate = patchedBody!.facts.find((f) => f.key === "daily_capacity_mt");
    expect(turnoverUpdate?.value).toBeNull();
    expect(capUpdate?.value).toBeNull();
  });

  it("shows dairy and meat capacity inputs conditionally and submits them (M-02)", async () => {
    let patchedBody: { facts: Array<{ key: string; value: unknown }> } | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s3", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s3/text")) {
        return mockJsonResponse({
          session_id: "s3",
          transcript: "Dairy unit 95 lakh",
          proposed_facts: [
            { key: "business_activity", value: "dairy", origin: "typed", status: "proposed" },
            { key: "annual_turnover_inr", value: 9500000, origin: "typed", status: "proposed" },
          ],
          state: "CONFIRM",
          message: "Review facts",
        });
      }
      if (target.endsWith("/sessions/s3/facts")) {
        patchedBody = JSON.parse(String(init?.body)) as typeof patchedBody;
        return mockJsonResponse(patchedBody?.facts ?? []);
      }
      if (target.endsWith("/sessions/s3/evaluate")) {
        return mockJsonResponse({
          pathway: "ESCALATE",
          verdict_decided: false,
          rule_version: "2026.04.01-v1",
          matched_rule_ids: [],
          source_ids: ["SRC-001", "SRC-003"],
          sources: [],
          reason: "Dairy capacity conflict (UQ-003).",
          next_question: null,
          unresolved_questions: ["UQ-003"],
          notes: [],
          requirements: [],
          diff: null,
          guidance_disclaimer: "Readiness guidance only, not an approval.",
        });
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    fireEvent.change(screen.getByLabelText(/Business description/i), { target: { value: "Dairy unit 95 lakh" } });
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));

    await waitFor(() => expect(screen.getByLabelText(/Daily liquid milk/i)).toBeInTheDocument());
    expect(screen.queryByLabelText(/Daily meat processing/i)).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Daily liquid milk/i), { target: { value: "60000" } });
    fireEvent.change(screen.getByLabelText(/Annual milk solids/i), { target: { value: "" } });
    fireEvent.click(screen.getByLabelText(/I confirm these facts are accurate/i));
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));

    await waitFor(() => expect(screen.getByText(/ESCALATE FOR HUMAN REVIEW/i)).toBeInTheDocument());
    expect(patchedBody!.facts.find((f) => f.key === "daily_milk_litres")?.value).toBe(60000);
    expect(patchedBody!.facts.find((f) => f.key === "annual_milk_solids_mt")?.value).toBeNull();
  });

  it("renders all 4 checklist groups, handles delete cancel, and surfaces delete API failure", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s4", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s4/text")) {
        return mockJsonResponse({
          session_id: "s4",
          transcript: "Snacks 6 crore",
          proposed_facts: [{ key: "annual_turnover_inr", value: 60000000, origin: "typed", status: "proposed" }],
          state: "CONFIRM",
          message: "Review",
        });
      }
      if (target.endsWith("/sessions/s4/facts")) {
        return mockJsonResponse([{ key: "annual_turnover_inr", value: 60000000, origin: "typed", status: "confirmed" }]);
      }
      if (target.endsWith("/sessions/s4/evaluate")) {
        return mockJsonResponse({
          pathway: "STATE",
          verdict_decided: true,
          rule_version: "2026.04.01-v1",
          matched_rule_ids: ["RULE-002"],
          source_ids: ["SRC-003"],
          sources: [],
          reason: "Turnover in State band.",
          next_question: null,
          unresolved_questions: [],
          notes: [],
          requirements: [
            { requirement_id: "R1", label: "Req Applicable", status: "applicable", reason: "Always", source_id: "SRC-001", rule_id: "RULE-012" },
            { requirement_id: "R2", label: "Req Conditional", status: "conditional", reason: "If applicable", source_id: "SRC-001", rule_id: "RULE-012" },
            { requirement_id: "R3", label: "Req Unresolved", status: "unresolved", reason: "Pending", source_id: "SRC-001", rule_id: "RULE-001" },
            { requirement_id: "R4", label: "Req Inapplicable", status: "inapplicable", reason: "Not triggered", source_id: "SRC-001", rule_id: "RULE-012" },
          ],
          diff: null,
          guidance_disclaimer: "Readiness guidance only, not an approval.",
        });
      }
      if (target.endsWith("/sessions/s4") && init?.method === "DELETE") {
        return mockJsonResponse({ detail: "Delete failed" }, 500);
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    fireEvent.change(screen.getByLabelText(/Business description/i), { target: { value: "Snacks 6 crore" } });
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByLabelText(/I confirm these facts are accurate/i)).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText(/I confirm these facts are accurate/i));
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));

    await waitFor(() => expect(screen.getByRole("button", { name: /View requirements checklist/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /View requirements checklist/i }));

    expect(screen.getByText(/Req Applicable/i)).toBeInTheDocument();
    expect(screen.getByText(/Req Conditional/i)).toBeInTheDocument();
    expect(screen.getByText(/Req Unresolved/i)).toBeInTheDocument();
    expect(screen.getByText(/Req Inapplicable/i)).toBeInTheDocument();

    // Cancel delete keeps user on checklist
    fireEvent.click(screen.getByRole("button", { name: /Delete session data/i }));
    fireEvent.click(screen.getByRole("button", { name: /Cancel/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText(/Documents & information checklist/i)).toBeInTheDocument();

    // Confirm delete failure displays error banner
    fireEvent.click(screen.getByRole("button", { name: /Delete session data/i }));
    fireEvent.click(screen.getByRole("button", { name: /Yes, delete/i }));
    await waitFor(() =>
      expect(screen.getByText(/Failed to delete session \(HTTP 500\)/i)).toBeInTheDocument(),
    );
  });

  it("shows voice unsupported fallback message cleanly when Web Speech API is absent", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" }),
    );
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    expect(screen.getByText(/Voice recognition is unavailable in this browser/i)).toBeInTheDocument();
  });

  it("supports individual candidate edit/confirm, reject, conflict checkbox, and doc remove confirm", async () => {
    let reviewedPayloads: Array<{ action: string; value?: unknown; resolve_conflict?: boolean }> = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s5", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s5/documents") && init?.method === "POST") {
        return mockJsonResponse(
          {
            id: "doc-1",
            session_id: "s5",
            filename: "sample.pdf",
            content_type: "application/pdf",
            size_bytes: 2048,
            status: "uploaded",
            text_preview: null,
            error_message: null,
            created_at: "2026-12-27T00:00:00Z",
          },
          201,
        );
      }
      if (target.endsWith("/sessions/s5/documents/doc-1/process")) {
        return mockJsonResponse({
          document: {
            id: "doc-1",
            session_id: "s5",
            filename: "sample.pdf",
            content_type: "application/pdf",
            size_bytes: 2048,
            status: "processed",
            text_preview: "turnover 2 crore",
            error_message: null,
            created_at: "2026-12-27T00:00:00Z",
          },
          extracted_facts: [
            {
              id: 101,
              key: "annual_turnover_inr",
              value: 20000000,
              origin: "ocr",
              status: "conflicting",
              review_status: "pending",
              evidence: "turnover 2 crore",
              confidence: "high",
              ambiguity_note: null,
              document_id: "doc-1",
              document_name: "sample.pdf",
            },
          ],
          message: "Extracted 1 candidate fact.",
        });
      }
      if (target.endsWith("/sessions/s5/extractions/101/review")) {
        const body = JSON.parse(String(init?.body)) as {
          action: string;
          value?: unknown;
          resolve_conflict?: boolean;
        };
        reviewedPayloads.push(body);
        return mockJsonResponse({
          extraction: {
            id: 101,
            key: "annual_turnover_inr",
            value: body.value ?? 20000000,
            origin: "ocr",
            status: body.action === "confirm" ? "confirmed" : "proposed",
            review_status: body.action === "confirm" ? "confirmed" : "rejected",
            evidence: "turnover 2 crore",
            confidence: "high",
            ambiguity_note: null,
            document_id: "doc-1",
            document_name: "sample.pdf",
          },
          updated_facts: [],
          message: "Reviewed.",
        });
      }
      if (target.endsWith("/sessions/s5/documents/doc-1") && init?.method === "DELETE") {
        return { ok: true, status: 204 } as Response;
      }
      if (target.endsWith("/sessions/s5/facts") || target.endsWith("/sessions/s5/extractions")) {
        return mockJsonResponse([]);
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const pdfFile = new File(["%PDF-1.4 sample"], "sample.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [pdfFile] } });

    await waitFor(() => expect(screen.getByText(/sample\.pdf/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Extract facts/i }));

    await waitFor(() => expect(screen.getByText(/CONFLICTING/i)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText(/Edit value for annual_turnover_inr/i), {
      target: { value: "18000000" },
    });
    fireEvent.click(screen.getByLabelText(/Resolve conflict by replacing existing value/i));
    fireEvent.click(screen.getByRole("button", { name: /^Confirm$/i }));

    await waitFor(() =>
      expect(reviewedPayloads[0]).toEqual({
        action: "confirm",
        value: 18000000,
        resolve_conflict: true,
      }),
    );

    // Inline document removal confirmation
    fireEvent.click(screen.getByRole("button", { name: /^Remove$/i }));
    fireEvent.click(screen.getByRole("button", { name: /Confirm remove/i }));
    await waitFor(() => expect(screen.queryByText(/sample\.pdf/i)).not.toBeInTheDocument());
  });

  it("renders action plan, toggles checklist task completion & reversal, and shows session history", async () => {
    const toggled: boolean[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          { id: "s6", language: "en", state: "COLLECT", rule_version: "2026.04.01-v1", created_at: "2026-12-27T00:00:00Z" },
          201,
        );
      }
      if (target.endsWith("/sessions/s6/text")) {
        return mockJsonResponse({
          session_id: "s6",
          transcript: "Snacks 6 crore",
          proposed_facts: [{ key: "annual_turnover_inr", value: 60000000, origin: "typed", status: "proposed" }],
          state: "CONFIRM",
          message: "Review",
        });
      }
      if (target.endsWith("/sessions/s6/facts")) {
        return mockJsonResponse([{ key: "annual_turnover_inr", value: 60000000, origin: "typed", status: "confirmed" }]);
      }
      if (target.endsWith("/sessions/s6/evaluate")) {
        return mockJsonResponse({
          pathway: "STATE",
          verdict_decided: true,
          rule_version: "2026.04.01-v1",
          matched_rule_ids: ["RULE-002", "RULE-012"],
          source_ids: ["SRC-003", "SRC-001"],
          sources: [],
          reason: "Turnover in State band.",
          next_question: null,
          unresolved_questions: [],
          notes: [],
          requirements: [
            { requirement_id: "FORM-B-08", label: "Water analysis report", status: "applicable", reason: "Schedule 2 Annexure-2", source_id: "SRC-001", rule_id: "RULE-012" },
          ],
          diff: null,
          guidance_disclaimer: "Readiness guidance only, not an approval.",
        });
      }
      if (target.endsWith("/sessions/s6/action-plan")) {
        return mockJsonResponse([
          {
            action_id: "ACT-REQ-FORM-B-08",
            title: "Prepare: Water analysis report",
            reason: "Schedule 2 Annexure-2",
            priority: 4,
            related_ref: "FORM-B-08",
            status: toggled.length > 0 && toggled[toggled.length - 1] ? "completed" : "pending",
            next_step: "Keep this document ready.",
          },
        ]);
      }
      if (target.endsWith("/sessions/s6/checklist") && (!init?.method || init.method === "GET")) {
        return mockJsonResponse({
          session_id: "s6",
          items: [
            { requirement_id: "FORM-B-08", label: "Water analysis report", status: "applicable", reason: "Schedule 2 Annexure-2", source_id: "SRC-001", rule_id: "RULE-012", completed: false },
          ],
          completed_count: 0,
          total_count: 1,
        });
      }
      if (target.endsWith("/sessions/s6/checklist/FORM-B-08") && init?.method === "PATCH") {
        const body = JSON.parse(String(init.body)) as { completed: boolean };
        toggled.push(body.completed);
        return mockJsonResponse({
          session_id: "s6",
          items: [
            { requirement_id: "FORM-B-08", label: "Water analysis report", status: "applicable", reason: "Schedule 2 Annexure-2", source_id: "SRC-001", rule_id: "RULE-012", completed: body.completed },
          ],
          completed_count: body.completed ? 1 : 0,
          total_count: 1,
        });
      }
      if (target.endsWith("/sessions/s6/history")) {
        return mockJsonResponse({
          session_id: "s6",
          events: [
            { session_id: "s6", event: "evaluation_recorded", payload: {}, created_at: "2026-12-27T12:00:00Z" },
          ],
        });
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    fireEvent.change(screen.getByLabelText(/Business description/i), { target: { value: "Snacks 6 crore" } });
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    await waitFor(() => expect(screen.getByLabelText(/I confirm these facts are accurate/i)).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText(/I confirm these facts are accurate/i));
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));

    await waitFor(() => expect(screen.getByText(/Prioritized action plan/i)).toBeInTheDocument());
    expect(screen.getByText(/P4 · Prepare: Water analysis report/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /View requirements checklist/i }));
    const checkbox = screen.getByLabelText(/Mark FORM-B-08 complete/i);
    fireEvent.click(checkbox);
    await waitFor(() => expect(screen.getByText(/1 of 1 preparation tasks marked complete/i)).toBeInTheDocument());
    fireEvent.click(checkbox);
    await waitFor(() => expect(screen.getByText(/0 of 1 preparation tasks marked complete/i)).toBeInTheDocument());
    expect(screen.getByText(/Session history \(read-only\)/i)).toBeInTheDocument();
    expect(screen.getByText(/evaluation_recorded/i)).toBeInTheDocument();
  });
});
