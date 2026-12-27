import { ActionPlanItem, EvaluationResult, Pathway } from "../api/client";

interface ResultProps {
  result: EvaluationResult;
  actionPlan?: ActionPlanItem[];
  onEditFacts: () => void;
  onViewChecklist: () => void;
}

function pathwayStyle(pathway: Pathway): { badge: string; label: string } {
  switch (pathway) {
    case "REGISTRATION":
      return {
        badge: "border-[#F0A24C]/50 bg-[#1D1510] text-[#F6C98F]",
        label: "REGISTRATION (Guidance)",
      };
    case "STATE":
      return {
        badge: "border-[#F0A24C]/50 bg-[#1D1510] text-[#F6C98F]",
        label: "STATE LICENCE (Guidance)",
      };
    case "CENTRAL":
      return {
        badge: "border-[#F0A24C]/50 bg-[#1D1510] text-[#F6C98F]",
        label: "CENTRAL LICENCE (Guidance)",
      };
    case "NEEDS_CLARIFICATION":
      return {
        badge: "border-sky-400/45 bg-sky-500/10 text-sky-200",
        label: "NEEDS CLARIFICATION",
      };
    case "ESCALATE":
      return {
        badge: "border-rose-400/45 bg-rose-500/10 text-rose-200",
        label: "ESCALATE FOR HUMAN REVIEW",
      };
  }
}

export function Result({ result, actionPlan = [], onEditFacts, onViewChecklist }: ResultProps) {
  const style = pathwayStyle(result.pathway);

  return (
    <section className="space-y-6">
      <div className="ns-card rounded-2xl p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
            Step 3 · Readiness pathway
          </p>
          <span className="text-xs text-[#ADADAD]">Rule version: {result.rule_version}</span>
        </div>

        <div className="mt-4">
          <span className={`inline-flex items-center gap-2 rounded-full border px-4 py-1.5 text-sm font-medium ${style.badge}`}>
            <span aria-hidden="true">●</span>
            {style.label}
          </span>
        </div>

        <h1 className="mt-4 text-2xl font-medium tracking-tight text-white sm:text-3xl">
          {result.verdict_decided
            ? "Deterministic guidance from verified rules"
            : "No automatic verdict issued"}
        </h1>

        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[#ADADAD]">
          {result.reason}
        </p>

        {result.diff && result.diff.changed && (
          <div className="mt-5 rounded-xl border border-[#F0A24C]/40 bg-[#1D1510]/70 p-4 text-sm text-[#F6C98F]">
            <strong className="text-white">What changed: </strong>
            {result.diff.previous_pathway ?? "None"} → {result.diff.new_pathway}
            {result.diff.reason ? ` (${result.diff.reason})` : ""}
          </div>
        )}

        {result.next_question && (
          <div className="mt-5 rounded-xl border border-sky-400/35 bg-sky-500/10 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-sky-200">
              Next question
            </p>
            <p className="mt-1 text-sm text-white">{result.next_question}</p>
          </div>
        )}

        {result.unresolved_questions.length > 0 && (
          <div className="mt-5 rounded-xl border border-rose-400/35 bg-rose-500/10 p-4 text-sm text-rose-100">
            <strong className="text-white">Open regulatory question(s): </strong>
            {result.unresolved_questions.join(", ")} — NiyamSetu does not guess when official text is ambiguous or unavailable.
          </div>
        )}

        <div className="mt-6 flex flex-wrap gap-3 text-xs text-[#ADADAD]">
          <span className="rounded-full border border-white/10 bg-black/30 px-3 py-1">
            Rules: {result.matched_rule_ids.length > 0 ? result.matched_rule_ids.join(", ") : "None (stopped safely)"}
          </span>
          <span className="rounded-full border border-white/10 bg-black/30 px-3 py-1">
            Sources: {result.source_ids.length > 0 ? result.source_ids.join(", ") : "None"}
          </span>
        </div>

        {result.notes.length > 0 && (
          <div className="mt-6 rounded-xl border border-white/10 bg-black/25 p-4 text-xs leading-relaxed text-[#ADADAD]">
            <p className="font-medium text-white">Regulatory note</p>
            {result.notes.map((n) => (
              <p key={n} className="mt-1">
                {n}
              </p>
            ))}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={onViewChecklist}
            className="ns-cta-glass rounded-full px-6 py-3 text-sm font-medium text-white"
          >
            View requirements checklist
          </button>
          <button
            type="button"
            onClick={onEditFacts}
            className="rounded-full border border-white/15 px-5 py-2.5 text-sm text-[#ADADAD] transition hover:border-white/30 hover:text-white"
          >
            Edit facts &amp; re-evaluate
          </button>
        </div>
      </div>

      {actionPlan.length > 0 && (
        <div className="ns-card rounded-2xl p-6 sm:p-8">
          <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
            Prioritized action plan
          </p>
          <p className="mt-1 text-xs text-[#ADADAD]">
            Suggested preparation order only. Completing actions does not guarantee FSSAI approval.
          </p>
          <ol className="mt-4 space-y-3">
            {actionPlan.slice(0, 6).map((act) => (
              <li key={act.action_id} className="rounded-xl border border-white/10 bg-black/25 p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-white">
                    P{act.priority} · {act.title}
                  </span>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] uppercase ${
                      act.status === "completed"
                        ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                        : "border-white/15 text-[#ADADAD]"
                    }`}
                  >
                    {act.status}
                  </span>
                </div>
                <p className="mt-1 text-[#ADADAD]">{act.next_step}</p>
              </li>
            ))}
          </ol>
        </div>
      )}

      {/* Official Source References */}
      <div className="ns-card rounded-2xl p-6 sm:p-8">
        <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
          Official source references
        </p>
        {result.sources.length === 0 ? (
          <p className="mt-3 text-sm text-[#ADADAD]">
            No source clauses were returned for this evaluation.
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            {result.sources.map((src) => (
              <article key={src.source_id} className="rounded-xl border border-white/10 bg-black/25 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-medium text-[#F0A24C]">{src.source_id}</span>
                  {src.effective_date && (
                    <span className="text-xs text-[#ADADAD]">
                      Effective: {src.effective_date}
                    </span>
                  )}
                </div>
                <h3 className="mt-1 text-sm font-medium text-white">{src.title}</h3>
                <p className="mt-1 text-xs text-[#ADADAD]">Clause: {src.clause}</p>
                {src.text && (
                  <p className="mt-2 text-xs leading-relaxed text-[#ADADAD]">{src.text}</p>
                )}
                {src.official_url && (
                  <a
                    href={src.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-block text-xs text-[#F0A24C] hover:underline"
                  >
                    Open official source ↗
                  </a>
                )}
              </article>
            ))}
          </div>
        )}
      </div>

      <p className="text-xs text-[#ADADAD]">{result.guidance_disclaimer}</p>
    </section>
  );
}
