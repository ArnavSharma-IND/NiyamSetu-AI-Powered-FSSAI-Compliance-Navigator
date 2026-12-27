import { useEffect, useState } from "react";
import {
  ActionPlanItem,
  ApiError,
  AuditEvent,
  createSession,
  deleteDocument,
  deleteSession,
  evaluateSession,
  EvaluationResult,
  ExtractedCandidateFact,
  FactRecord,
  FactUpdateItem,
  fetchActionPlan,
  fetchChecklist,
  fetchHealth,
  fetchSessionHistory,
  listExtractions,
  listFacts,
  patchFacts,
  processDocument,
  reviewExtraction,
  submitText,
  SupportedLanguage,
  updateChecklistTask,
  uploadDocument,
  UploadedDocumentResponse,
} from "./api/client";
import { BridgeMark } from "./components/BridgeMark";
import { AppStep, ProgressBar } from "./components/ProgressBar";
import { Checklist } from "./pages/Checklist";
import { Confirm } from "./pages/Confirm";
import { Intake } from "./pages/Intake";
import { Landing } from "./pages/Landing";
import { Result } from "./pages/Result";

type View = "landing" | AppStep;

/**
 * Deterministically reconcile newly proposed facts with existing session facts.
 * - Unchanged facts retain their existing status (e.g. confirmed stays confirmed).
 * - New keys are added as proposed.
 * - If a previously confirmed fact receives a different value, it becomes conflicting.
 * - If an unconfirmed/conflicting fact receives a new value, the new proposed value wins.
 */
export function reconcileProposedFacts(
  existing: FactRecord[],
  incoming: FactRecord[],
): FactRecord[] {
  const map = new Map<string, FactRecord>();
  for (const fact of existing) {
    map.set(fact.key, fact);
  }
  for (const next of incoming) {
    const prev = map.get(next.key);
    if (!prev) {
      map.set(next.key, next);
      continue;
    }
    const sameValue = JSON.stringify(prev.value) === JSON.stringify(next.value);
    if (sameValue) {
      continue;
    }
    if (prev.status === "confirmed") {
      map.set(next.key, {
        ...next,
        status: "conflicting",
      });
    } else {
      map.set(next.key, next);
    }
  }
  return Array.from(map.values());
}

export default function App() {
  const [view, setView] = useState<View>("landing");
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [language, setLanguage] = useState<SupportedLanguage>("en");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [initialIntakeText, setInitialIntakeText] = useState<string>("");
  const [facts, setFacts] = useState<FactRecord[]>([]);
  const [documents, setDocuments] = useState<UploadedDocumentResponse[]>([]);
  const [extractedFacts, setExtractedFacts] = useState<ExtractedCandidateFact[]>([]);
  const [actionPlan, setActionPlan] = useState<ActionPlanItem[]>([]);
  const [completedChecklistIds, setCompletedChecklistIds] = useState<string[]>([]);
  const [history, setHistory] = useState<AuditEvent[]>([]);
  const [result, setResult] = useState<EvaluationResult | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((h) => setApiHealthy(h.status === "ok"))
      .catch(() => {
        if (!controller.signal.aborted) setApiHealthy(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!showDeleteModal) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && !isBusy) {
        setShowDeleteModal(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showDeleteModal, isBusy]);

  async function ensureSession(selectedLang: SupportedLanguage): Promise<string> {
    if (sessionId) return sessionId;
    const created = await createSession(selectedLang);
    setSessionId(created.id);
    return created.id;
  }

  async function handleStartIntake(initialDescription?: string) {
    setError(null);
    if (initialDescription) {
      setInitialIntakeText(initialDescription);
    }
    setView("intake");
  }

  async function handleIntakeSubmit(text: string, origin: "typed" | "speech" = "typed") {
    setIsBusy(true);
    setError(null);
    try {
      const sid = await ensureSession(language);
      const res = await submitText(sid, text, origin);
      setApiHealthy(true);
      setFacts((prev) => reconcileProposedFacts(prev, res.proposed_facts));
      if (res.extracted_facts && res.extracted_facts.length > 0) {
        setExtractedFacts(res.extracted_facts);
      }
      setView("confirm");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reach the NiyamSetu API.");
      if (err instanceof ApiError) {
        // Server responded with an HTTP status (e.g. 422/404/500), so it is reachable.
        setApiHealthy(true);
      } else {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function handleUploadDocument(file: File) {
    setIsBusy(true);
    setError(null);
    try {
      const sid = await ensureSession(language);
      const doc = await uploadDocument(sid, file);
      setApiHealthy(true);
      setDocuments((prev) => [...prev, doc]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
      if (!(err instanceof ApiError)) {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function handleProcessDocument(documentId: string) {
    setIsBusy(true);
    setError(null);
    try {
      const sid = await ensureSession(language);
      const res = await processDocument(sid, documentId);
      setApiHealthy(true);
      setDocuments((prev) => prev.map((d) => (d.id === documentId ? res.document : d)));
      if (res.extracted_facts.length > 0) {
        setExtractedFacts((prev) => [...prev, ...res.extracted_facts]);
        const asProposed: FactRecord[] = res.extracted_facts.map((ef) => ({
          key: ef.key,
          value: ef.value,
          origin: ef.origin,
          status: ef.status,
        }));
        setFacts((prev) => reconcileProposedFacts(prev, asProposed));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document processing failed.");
      if (!(err instanceof ApiError)) {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function handleDeleteDocument(documentId: string) {
    setIsBusy(true);
    setError(null);
    try {
      if (sessionId) {
        await deleteDocument(sessionId, documentId);
        const [refreshedFacts, refreshedExtractions] = await Promise.all([
          listFacts(sessionId),
          listExtractions(sessionId),
        ]);
        setFacts(refreshedFacts);
        setExtractedFacts(refreshedExtractions);
      }
      setDocuments((prev) => prev.filter((d) => d.id !== documentId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove document.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleReviewExtraction(
    extractionId: number,
    action: "confirm" | "reject" | "leave_unresolved",
    editedValue?: unknown,
    resolveConflict = false,
  ) {
    setIsBusy(true);
    setError(null);
    try {
      const sid = await ensureSession(language);
      const res = await reviewExtraction(sid, extractionId, {
        action,
        value: editedValue,
        resolve_conflict: resolveConflict,
      });
      setApiHealthy(true);
      setFacts(res.updated_facts);
      setExtractedFacts((prev) =>
        prev.map((ef) => (ef.id === extractionId ? res.extraction : ef)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to review extracted fact.");
      if (!(err instanceof ApiError)) {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function handleConfirmAndEvaluate(updates: FactUpdateItem[]) {
    setIsBusy(true);
    setError(null);
    try {
      const sid = await ensureSession(language);
      const updated = await patchFacts(sid, updates);
      setFacts(updated);
      const evalRes = await evaluateSession(sid);
      setApiHealthy(true);
      setResult(evalRes);
      try {
        const [plan, cl, hist] = await Promise.all([
          fetchActionPlan(sid),
          fetchChecklist(sid),
          fetchSessionHistory(sid),
        ]);
        setActionPlan(plan);
        setCompletedChecklistIds(cl.items.filter((i) => i.completed).map((i) => i.requirement_id));
        setHistory(hist.events);
      } catch {
        // Optional enrichment endpoints; evaluation result remains usable.
      }
      setView("result");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed. Please try again.");
      if (!(err instanceof ApiError)) {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function handleToggleChecklistTask(requirementId: string, completed: boolean) {
    if (!sessionId) return;
    setError(null);
    try {
      const cl = await updateChecklistTask(sessionId, requirementId, completed);
      setCompletedChecklistIds(cl.items.filter((i) => i.completed).map((i) => i.requirement_id));
      const [plan, hist] = await Promise.all([
        fetchActionPlan(sessionId),
        fetchSessionHistory(sessionId),
      ]);
      setActionPlan(plan);
      setHistory(hist.events);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update checklist task.");
    }
  }

  async function handleConfirmDelete() {
    setIsBusy(true);
    setError(null);
    try {
      if (sessionId) {
        await deleteSession(sessionId);
      }
      setApiHealthy(true);
      setSessionId(null);
      setFacts([]);
      setDocuments([]);
      setExtractedFacts([]);
      setActionPlan([]);
      setCompletedChecklistIds([]);
      setHistory([]);
      setResult(null);
      setInitialIntakeText("");
      setShowDeleteModal(false);
      setView("landing");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to delete session.");
      setShowDeleteModal(false);
      if (!(err instanceof ApiError)) {
        setApiHealthy(false);
      }
    } finally {
      setIsBusy(false);
    }
  }

  const deleteModal = showDeleteModal && (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-dialog-title"
    >
      <div className="ns-card w-full max-w-md rounded-2xl p-6">
        <h2 id="delete-dialog-title" className="text-lg font-medium text-white">
          Delete this session?
        </h2>
        <p className="mt-2 text-sm text-[#ADADAD]">
          This permanently erases your entered facts, evaluations, and audit history from the local session store.
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            disabled={isBusy}
            onClick={() => setShowDeleteModal(false)}
            className="rounded-full border border-white/15 px-4 py-2 text-sm text-[#ADADAD] hover:text-white"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => void handleConfirmDelete()}
            className="rounded-full border border-rose-500/50 bg-rose-500/20 px-4 py-2 text-sm font-medium text-rose-200 hover:bg-rose-500/30"
          >
            {isBusy ? "Deleting…" : "Yes, delete"}
          </button>
        </div>
      </div>
    </div>
  );

  if (view === "landing") {
    return (
      <>
        <Landing
          onStartIntake={(desc) => void handleStartIntake(desc)}
          apiHealthy={apiHealthy}
          hasActiveSession={sessionId !== null}
          onDeleteRequest={() => setShowDeleteModal(true)}
          isBusy={isBusy}
        />
        {deleteModal}
      </>
    );
  }

  return (
    <div className="min-h-screen bg-[#0D0D0D] text-white">
      <header className="border-b border-white/10 bg-[#0D0D0D]/95">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <button
            type="button"
            onClick={() => setView("landing")}
            className="flex items-center gap-2.5 text-white"
          >
            <BridgeMark className="h-7 w-7" />
            <span className="text-base font-medium tracking-tight">niyamsetu</span>
          </button>
          <p className="text-xs text-[#ADADAD]">
            Readiness guidance only, not an approval.
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-6 px-5 py-8 sm:px-8">
        {apiHealthy === false && (
          <div
            className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-sm text-rose-200"
            role="alert"
          >
            The NiyamSetu backend API appears offline. Start FastAPI on localhost:8000 and retry.
          </div>
        )}

        <ProgressBar
          current={view}
          onNavigate={(step) => {
            setError(null);
            setView(step);
          }}
          hasFacts={facts.length > 0 || sessionId !== null}
          hasResult={result !== null}
        />

        {view === "intake" && (
          <Intake
            initialText={initialIntakeText}
            language={language}
            onLanguageChange={setLanguage}
            onSubmitDescription={handleIntakeSubmit}
            documents={documents}
            extractedFacts={extractedFacts}
            onUploadDocument={handleUploadDocument}
            onProcessDocument={handleProcessDocument}
            onDeleteDocument={handleDeleteDocument}
            onReviewExtraction={handleReviewExtraction}
            onContinueToConfirm={() => setView("confirm")}
            isBusy={isBusy}
            error={error}
          />
        )}

        {view === "confirm" && (
          <Confirm
            facts={facts}
            onConfirmAndEvaluate={handleConfirmAndEvaluate}
            onBackToIntake={() => {
              setError(null);
              setView("intake");
            }}
            isBusy={isBusy}
            error={error}
          />
        )}

        {view === "result" && result && (
          <Result
            result={result}
            actionPlan={actionPlan}
            onEditFacts={() => {
              setError(null);
              setView("confirm");
            }}
            onViewChecklist={() => setView("checklist")}
          />
        )}

        {view === "checklist" && result && (
          <Checklist
            requirements={result.requirements}
            completedIds={completedChecklistIds}
            onToggleTask={(reqId, done) => void handleToggleChecklistTask(reqId, done)}
            documents={documents}
            history={history}
            onBackToResult={() => setView("result")}
            onEditFacts={() => setView("confirm")}
            onDeleteRequest={() => setShowDeleteModal(true)}
          />
        )}

        {error && (view === "result" || view === "checklist") && (
          <div
            className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-sm text-rose-200"
            role="alert"
          >
            {error}
          </div>
        )}
      </main>

      {deleteModal}
    </div>
  );
}
