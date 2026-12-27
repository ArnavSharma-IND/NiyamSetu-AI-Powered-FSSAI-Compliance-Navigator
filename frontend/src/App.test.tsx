import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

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

  it("completes typed intake -> confirm -> unresolved result -> checklist journey", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const target = String(url);
      if (target.endsWith("/health")) {
        return mockJsonResponse({ status: "ok", service: "niyamsetu-api", version: "0.2.0" });
      }
      if (target.endsWith("/sessions") && init?.method === "POST") {
        return mockJsonResponse(
          {
            id: "sess-123",
            language: "en",
            state: "COLLECT",
            rule_version: "2026.04.01-v1",
            created_at: "2026-12-27T00:00:00Z",
          },
          201,
        );
      }
      if (target.endsWith("/sessions/sess-123/text")) {
        return mockJsonResponse({
          session_id: "sess-123",
          transcript: "Packaged snacks turnover 1.2 crore and 2.5 MT/day",
          proposed_facts: [
            { key: "annual_turnover_inr", value: 12000000, origin: "typed", status: "proposed" },
            { key: "daily_capacity_mt", value: 2.5, origin: "typed", status: "proposed" },
            { key: "business_activity", value: "general_manufacturing", origin: "typed", status: "proposed" },
          ],
          state: "CONFIRM",
          message: "Review and confirm proposed facts before evaluation.",
        });
      }
      if (target.endsWith("/sessions/sess-123/facts")) {
        return mockJsonResponse([
          { key: "annual_turnover_inr", value: 12000000, origin: "typed", status: "confirmed" },
          { key: "daily_capacity_mt", value: 2.5, origin: "typed", status: "confirmed" },
          { key: "business_activity", value: "general_manufacturing", origin: "typed", status: "confirmed" },
        ]);
      }
      if (target.endsWith("/sessions/sess-123/evaluate")) {
        return mockJsonResponse({
          pathway: "ESCALATE",
          verdict_decided: false,
          rule_version: "2026.04.01-v1",
          matched_rule_ids: [],
          source_ids: ["SRC-001", "SRC-003"],
          sources: [
            {
              source_id: "SRC-003",
              title: "FSSAI Order 13 March 2026",
              official_url: "https://www.fssai.gov.in/",
              effective_date: "2026-04-01",
              clause: "Para 3-5",
              text: "Turnover up to Rs. 1.5 crore.",
            },
          ],
          reason: "Potential conflict (UQ-003): capacity > 2 MT/day vs turnover band.",
          next_question: null,
          unresolved_questions: ["UQ-003"],
          notes: [],
          requirements: [
            {
              requirement_id: "FORM-A-UNRESOLVED",
              label: "Additional FoSCoS supporting-document uploads",
              status: "unresolved",
              reason: "SRC-006 returned 404.",
              source_id: "SRC-001",
              rule_id: "RULE-001",
            },
          ],
          diff: null,
          guidance_disclaimer: "Readiness guidance only, not an approval.",
        });
      }
      if (target.endsWith("/sessions/sess-123") && init?.method === "DELETE") {
        return { ok: true, status: 204 } as Response;
      }
      throw new Error(`Unexpected fetch: ${target}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));

    // Empty validation check
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/Please enter a short description/i);

    fireEvent.change(screen.getByLabelText(/Business description/i), {
      target: { value: "Packaged snacks turnover 1.2 crore and 2.5 MT/day" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Extract & review facts/i }));

    await waitFor(() => expect(screen.getByText(/Review and confirm your facts/i)).toBeInTheDocument());

    // Must explicitly confirm before evaluation
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/confirmation box/i);

    fireEvent.click(screen.getByLabelText(/I confirm these facts are accurate/i));
    fireEvent.click(screen.getByRole("button", { name: /Confirm facts & evaluate/i }));

    await waitFor(() => expect(screen.getByText(/ESCALATE FOR HUMAN REVIEW/i)).toBeInTheDocument());
    expect(screen.getAllByText(/UQ-003/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Effective: 2026-04-01/)).toBeInTheDocument();

    // Checklist view shows unresolved item
    fireEvent.click(screen.getByRole("button", { name: /View requirements checklist/i }));
    expect(screen.getByText(/Additional FoSCoS supporting-document uploads/i)).toBeInTheDocument();

    // Delete confirmation dialog
    fireEvent.click(screen.getByRole("button", { name: /Delete session data/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Yes, delete/i }));

    await waitFor(() => expect(screen.getByText(/Know the rule\./i)).toBeInTheDocument());
    expect(fetchMock).toHaveBeenCalled();
  });

  it("shows API offline error state when health check fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("Network down"));

    render(<App />);
    await waitFor(() => expect(screen.getByText(/API offline/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Check my readiness/i }));
    expect(screen.getByText(/backend API appears offline/i)).toBeInTheDocument();
  });
});
