import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders backend health status when /health returns ok", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        status: "ok",
        service: "niyamsetu-api",
        version: "0.1.0",
      }),
    } as Response);

    render(<App />);

    expect(screen.getByText(/checking backend health/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/backend healthy \(ok\)/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/niyamsetu-api/i)).toBeInTheDocument();
    expect(screen.getByText(/0\.1\.0/)).toBeInTheDocument();
  });

  it("renders error state when /health fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("Network down"));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/backend unavailable/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/network down/i)).toBeInTheDocument();
  });
});
