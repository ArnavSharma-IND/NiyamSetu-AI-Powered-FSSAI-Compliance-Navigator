import { useEffect, useState } from "react";

interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

type HealthState =
  | { kind: "loading" }
  | { kind: "ok"; data: HealthResponse }
  | { kind: "error"; message: string };

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

export default function App() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();

    async function checkHealth() {
      try {
        const res = await fetch(`${API_BASE_URL}/health`, {
          signal: controller.signal,
        });
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const data = (await res.json()) as HealthResponse;
        setHealth({ kind: "ok", data });
      } catch (err) {
        if (controller.signal.aborted) return;
        const message = err instanceof Error ? err.message : "Unable to reach API";
        setHealth({ kind: "error", message });
      }
    }

    void checkHealth();
    return () => controller.abort();
  }, []);

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100 flex items-center justify-center p-6">
      <section className="w-full max-w-md rounded-xl border border-neutral-800 bg-neutral-900 p-6 shadow-lg">
        <p className="text-xs uppercase tracking-widest text-amber-400">
          NiyamSetu &middot; Phase 1 Foundation
        </p>
        <h1 className="mt-2 text-2xl font-semibold text-white">
          API Health Status
        </h1>
        <p className="mt-1 text-sm text-neutral-400">
          Readiness guidance only, not an approval. Nothing is submitted to any government portal.
        </p>

        <div className="mt-6 rounded-lg border border-neutral-800 bg-neutral-950 p-4" role="status" aria-live="polite">
          {health.kind === "loading" && (
            <p className="text-sm text-neutral-300">Checking backend health…</p>
          )}

          {health.kind === "ok" && (
            <div className="space-y-1">
              <p className="text-sm font-medium text-emerald-400">
                Backend healthy ({health.data.status})
              </p>
              <p className="text-xs text-neutral-400">
                Service: {health.data.service} &middot; Version: {health.data.version}
              </p>
            </div>
          )}

          {health.kind === "error" && (
            <div className="space-y-1">
              <p className="text-sm font-medium text-rose-400">
                Backend unavailable
              </p>
              <p className="text-xs text-neutral-400">{health.message}</p>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
