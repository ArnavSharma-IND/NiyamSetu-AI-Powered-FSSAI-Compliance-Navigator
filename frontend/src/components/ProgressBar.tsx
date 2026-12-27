export type AppStep = "intake" | "confirm" | "result" | "checklist";

interface ProgressBarProps {
  current: AppStep;
  onNavigate: (step: AppStep) => void;
  hasFacts: boolean;
  hasResult: boolean;
}

const STEPS: { id: AppStep; label: string }[] = [
  { id: "intake", label: "Intake" },
  { id: "confirm", label: "Confirm facts" },
  { id: "result", label: "Pathway" },
  { id: "checklist", label: "Checklist" },
];

export function ProgressBar({ current, onNavigate, hasFacts, hasResult }: ProgressBarProps) {
  const currentIdx = STEPS.findIndex((s) => s.id === current);

  return (
    <nav aria-label="Readiness journey progress" className="w-full">
      <ol className="flex flex-wrap items-center gap-2 sm:gap-3">
        {STEPS.map((step, idx) => {
          const isCurrent = step.id === current;
          const isDone = idx < currentIdx;
          const disabled =
            (step.id === "confirm" && !hasFacts) ||
            ((step.id === "result" || step.id === "checklist") && !hasResult);

          return (
            <li key={step.id} className="flex items-center gap-2">
              <button
                type="button"
                disabled={disabled}
                onClick={() => onNavigate(step.id)}
                aria-current={isCurrent ? "step" : undefined}
                className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium transition ${
                  isCurrent
                    ? "border border-[#F0A24C]/70 bg-[#1D1510] text-white"
                    : isDone
                      ? "border border-white/15 bg-white/5 text-[#F0A24C] hover:border-[#F0A24C]/40"
                      : "border border-white/10 text-[#7D7D7D]"
                } disabled:cursor-not-allowed disabled:opacity-50`}
              >
                <span
                  className={`inline-flex h-4 w-4 items-center justify-center rounded-full text-[10px] ${
                    isCurrent
                      ? "bg-[#F0A24C] text-[#0D0D0D]"
                      : isDone
                        ? "bg-[#F0A24C]/25 text-[#F0A24C]"
                        : "bg-white/10 text-[#7D7D7D]"
                  }`}
                >
                  {idx + 1}
                </span>
                <span>{step.label}</span>
              </button>
              {idx < STEPS.length - 1 && (
                <span className="hidden text-[#7D7D7D] sm:inline" aria-hidden="true">
                  /
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
