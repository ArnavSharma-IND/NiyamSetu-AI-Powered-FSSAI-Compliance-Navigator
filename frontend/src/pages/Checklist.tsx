import {
  AuditEvent,
  RequirementItem,
  RequirementStatus,
  UploadedDocumentResponse,
} from "../api/client";

interface ChecklistProps {
  requirements: RequirementItem[];
  completedIds?: string[];
  onToggleTask?: (requirementId: string, completed: boolean) => void;
  documents?: UploadedDocumentResponse[];
  history?: AuditEvent[];
  onBackToResult: () => void;
  onEditFacts: () => void;
  onDeleteRequest: () => void;
}

const GROUP_META: { status: RequirementStatus; title: string; subtitle: string; badge: string }[] = [
  {
    status: "applicable",
    title: "Applicable",
    subtitle: "Required for submission or statutory declaration under the matched pathway.",
    badge: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  },
  {
    status: "conditional",
    title: "Conditional",
    subtitle: "Keep ready if the specific business condition applies to your unit.",
    badge: "border-sky-400/40 bg-sky-500/10 text-sky-200",
  },
  {
    status: "unresolved",
    title: "Unresolved",
    subtitle: "Not yet verified in archived official sources — confirm directly on foscos.fssai.gov.in.",
    badge: "border-[#F0A24C]/45 bg-[#1D1510] text-[#F6C98F]",
  },
  {
    status: "inapplicable",
    title: "Inapplicable",
    subtitle: "Not triggered by the currently confirmed facts.",
    badge: "border-white/15 bg-white/5 text-[#ADADAD]",
  },
];

export function Checklist({
  requirements,
  completedIds = [],
  onToggleTask,
  documents = [],
  history = [],
  onBackToResult,
  onEditFacts,
  onDeleteRequest,
}: ChecklistProps) {
  const completedSet = new Set(completedIds);
  const completedCount = requirements.filter((r) => completedSet.has(r.requirement_id)).length;

  return (
    <section className="ns-card rounded-2xl p-6 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
          Step 4 · Readiness checklist
        </p>
        {requirements.length > 0 && (
          <span className="text-xs text-[#ADADAD]">
            {completedCount} of {requirements.length} preparation tasks marked complete
          </span>
        )}
      </div>
      <h1 className="mt-2 text-2xl font-medium tracking-tight text-white sm:text-3xl">
        Documents &amp; information checklist
      </h1>
      <p className="mt-2 max-w-2xl text-sm text-[#ADADAD]">
        Readiness guidance only, not an approval. Do not upload or store Aadhaar or PAN numbers here.
      </p>

      {requirements.length === 0 ? (
        <div className="mt-6 rounded-xl border border-white/10 bg-black/25 p-6 text-sm text-[#ADADAD]">
          No document checklist is available yet because the evaluation requires clarification or human escalation.
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {GROUP_META.map((group) => {
            const items = requirements.filter((r) => r.status === group.status);
            if (items.length === 0) return null;
            return (
              <div key={group.status} className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-2">
                  <div>
                    <h2 className="text-base font-medium text-white">
                      {group.title} ({items.length})
                    </h2>
                    <p className="text-xs text-[#ADADAD]">{group.subtitle}</p>
                  </div>
                  <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-medium uppercase ${group.badge}`}>
                    {group.status}
                  </span>
                </div>
                <ul className="space-y-2.5">
                  {items.map((item) => {
                    const isDone = completedSet.has(item.requirement_id);
                    return (
                      <li
                        key={item.requirement_id}
                        className="rounded-xl border border-white/10 bg-black/25 p-4"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="flex items-start gap-2.5">
                            {onToggleTask && (
                              <input
                                type="checkbox"
                                checked={isDone}
                                aria-label={`Mark ${item.requirement_id} complete`}
                                onChange={(e) => onToggleTask(item.requirement_id, e.target.checked)}
                                className="mt-1 h-4 w-4 accent-[#F0A24C]"
                              />
                            )}
                            <p className={`text-sm font-medium ${isDone ? "text-emerald-200 line-through" : "text-white"}`}>
                              {item.label}
                            </p>
                          </div>
                          <span className="text-[11px] text-[#ADADAD]">
                            {item.requirement_id} · {item.source_id}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-[#ADADAD]">{item.reason}</p>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </div>
      )}

      {documents.length > 0 && (
        <div className="mt-8 border-t border-white/10 pt-6">
          <h2 className="text-sm font-medium text-white">Uploaded document tracker</h2>
          <p className="mt-0.5 text-xs text-[#ADADAD]">
            Uploading a document does not mark a regulatory requirement as officially accepted.
          </p>
          <ul className="mt-3 space-y-2 text-xs">
            {documents.map((doc) => (
              <li key={doc.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/10 bg-black/25 px-3 py-2">
                <span className="text-white">{doc.filename}</span>
                <span className="text-[#F6C98F]">{doc.status}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {history.length > 0 && (
        <div className="mt-8 border-t border-white/10 pt-6">
          <h2 className="text-sm font-medium text-white">Session history (read-only)</h2>
          <ul className="mt-3 max-h-48 space-y-1.5 overflow-auto text-xs text-[#ADADAD]">
            {history.map((ev, idx) => (
              <li key={`${ev.event}-${idx}`} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/10 bg-black/20 px-3 py-1.5">
                <span className="text-white">{ev.event}</span>
                <span className="text-[11px]">{ev.created_at}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-8 flex flex-wrap items-center gap-4 border-t border-white/10 pt-6">
        <button
          type="button"
          onClick={onBackToResult}
          className="rounded-full border border-white/15 px-5 py-2.5 text-sm text-white transition hover:border-[#F0A24C]/50 hover:text-[#F0A24C]"
        >
          Back to pathway
        </button>
        <button
          type="button"
          onClick={onEditFacts}
          className="rounded-full border border-white/15 px-5 py-2.5 text-sm text-[#ADADAD] transition hover:border-white/30 hover:text-white"
        >
          Edit facts
        </button>
        <button
          type="button"
          onClick={onDeleteRequest}
          className="ml-auto rounded-full border border-rose-500/35 px-4 py-2 text-xs text-rose-300 transition hover:bg-rose-500/10"
        >
          Delete session data
        </button>
      </div>
    </section>
  );
}
