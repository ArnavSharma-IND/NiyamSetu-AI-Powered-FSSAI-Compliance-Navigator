import { FormEvent, useMemo, useState } from "react";
import { BusinessActivity, FactRecord, FactUpdateItem } from "../api/client";

interface ConfirmProps {
  facts: FactRecord[];
  onConfirmAndEvaluate: (updates: FactUpdateItem[]) => Promise<void>;
  onBackToIntake: () => void;
  isBusy: boolean;
  error: string | null;
}

const ACTIVITIES: { value: BusinessActivity; label: string }[] = [
  { value: "general_manufacturing", label: "General food manufacturing (snacks, spices, bakery, etc.)" },
  { value: "grain_cereal_pulse_milling", label: "Grain / cereal / pulse milling" },
  { value: "dairy", label: "Dairy / milk processing" },
  { value: "meat_processing", label: "Meat / fish processing" },
  { value: "edible_oil", label: "Edible oil processing" },
  { value: "street_vendor", label: "Street food vendor (Street Vendors Act 2014)" },
  { value: "novel_or_nutraceutical", label: "Novel / proprietary / nutraceutical food" },
  { value: "non_food", label: "Non-food product (out of FSSAI scope)" },
  { value: "unclear", label: "Unclear / not sure" },
];

function getFactValue<T>(facts: FactRecord[], key: string): T | undefined {
  return facts.find((f) => f.key === key)?.value as T | undefined;
}

function getFactStatus(facts: FactRecord[], key: string): string {
  return facts.find((f) => f.key === key)?.status ?? "missing";
}

function statusPill(status: string) {
  if (status === "confirmed") {
    return (
      <span className="rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium uppercase text-emerald-300">
        Confirmed
      </span>
    );
  }
  if (status === "conflicting") {
    return (
      <span className="rounded-full border border-rose-500/40 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium uppercase text-rose-300">
        Conflicting
      </span>
    );
  }
  if (status === "proposed") {
    return (
      <span className="rounded-full border border-[#F0A24C]/40 bg-[#1D1510] px-2 py-0.5 text-[10px] font-medium uppercase text-[#F0A24C]">
        Proposed
      </span>
    );
  }
  return (
    <span className="rounded-full border border-white/15 bg-white/5 px-2 py-0.5 text-[10px] font-medium uppercase text-[#ADADAD]">
      Missing
    </span>
  );
}

export function Confirm({
  facts,
  onConfirmAndEvaluate,
  onBackToIntake,
  isBusy,
  error,
}: ConfirmProps) {
  const initialTurnover = getFactValue<number>(facts, "annual_turnover_inr");
  const initialActivity = getFactValue<BusinessActivity>(facts, "business_activity") ?? "general_manufacturing";
  const initialCapacity = getFactValue<number>(facts, "daily_capacity_mt");

  const [turnover, setTurnover] = useState<string>(initialTurnover !== undefined ? String(initialTurnover) : "");
  const [activity, setActivity] = useState<BusinessActivity>(initialActivity);
  const [capacityMt, setCapacityMt] = useState<string>(initialCapacity !== undefined ? String(initialCapacity) : "");
  const [isEou, setIsEou] = useState<boolean>(Boolean(getFactValue<boolean>(facts, "is_100_percent_eou")));
  const [importsIngredients, setImportsIngredients] = useState<boolean>(
    Boolean(getFactValue<boolean>(facts, "imports_commercial_ingredients")),
  );
  const [multiState, setMultiState] = useState<boolean>(
    Boolean(getFactValue<boolean>(facts, "multi_state_operation")),
  );
  const [sellsOnline, setSellsOnline] = useState<boolean>(
    Boolean(getFactValue<boolean>(facts, "sells_via_ecommerce")),
  );
  const [explicitConfirm, setExplicitConfirm] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const hasConflict = useMemo(
    () => facts.some((f) => f.status === "conflicting"),
    [facts],
  );

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!explicitConfirm) {
      setValidationError("Please tick the confirmation box to confirm these facts before evaluation.");
      return;
    }

    const parsedTurnover = turnover.trim() === "" ? null : Number(turnover);
    if (parsedTurnover !== null && (Number.isNaN(parsedTurnover) || parsedTurnover < 0)) {
      setValidationError("Annual turnover must be a non-negative number in INR.");
      return;
    }

    const parsedCap = capacityMt.trim() === "" ? null : Number(capacityMt);
    if (parsedCap !== null && (Number.isNaN(parsedCap) || parsedCap < 0)) {
      setValidationError("Daily capacity must be a non-negative number in MT/day.");
      return;
    }

    setValidationError(null);

    const updates: FactUpdateItem[] = [
      { key: "business_activity", value: activity, origin: "typed", status: "confirmed" },
      { key: "is_100_percent_eou", value: isEou, origin: "typed", status: "confirmed" },
      {
        key: "imports_commercial_ingredients",
        value: importsIngredients,
        origin: "typed",
        status: "confirmed",
      },
      { key: "multi_state_operation", value: multiState, origin: "typed", status: "confirmed" },
      { key: "sells_via_ecommerce", value: sellsOnline, origin: "typed", status: "confirmed" },
    ];

    if (parsedTurnover !== null) {
      updates.push({
        key: "annual_turnover_inr",
        value: parsedTurnover,
        origin: "typed",
        status: "confirmed",
      });
    }

    if (parsedCap !== null) {
      updates.push({
        key: "daily_capacity_mt",
        value: parsedCap,
        origin: "typed",
        status: "confirmed",
      });
    }

    await onConfirmAndEvaluate(updates);
  }

  return (
    <section className="ns-card rounded-2xl p-6 sm:p-8">
      <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
        Step 2 · Confirm facts
      </p>
      <h1 className="mt-2 text-2xl font-medium tracking-tight text-white sm:text-3xl">
        Review and confirm your facts
      </h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#ADADAD]">
        Only <strong className="text-white">confirmed</strong> facts reach the deterministic rule engine. Edit any value that looks wrong.
      </p>

      {hasConflict && (
        <div className="mt-4 rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-sm text-rose-200" role="alert">
          Conflicting values were detected in your session. Confirm the accurate value below to resolve the conflict.
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="fact-turnover" className="text-xs font-medium text-[#ADADAD]">
                Annual turnover (INR)
              </label>
              {statusPill(getFactStatus(facts, "annual_turnover_inr"))}
            </div>
            <input
              id="fact-turnover"
              type="number"
              min={0}
              step="any"
              value={turnover}
              onChange={(e) => setTurnover(e.target.value)}
              placeholder="e.g. 12000000 (₹1.2 Cr)"
              className="mt-1.5 w-full rounded-xl border border-white/15 bg-[#0D0D0D] px-3.5 py-2.5 text-sm text-white placeholder-[#7D7D7D] focus:border-[#F0A24C]/70 focus:outline-none"
            />
            <p className="mt-1 text-[11px] text-[#ADADAD]">
              Quick check: ₹1.5 Cr = 15,000,000 · ₹50 Cr = 500,000,000
            </p>
          </div>

          <div>
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="fact-capacity" className="text-xs font-medium text-[#ADADAD]">
                Installed daily capacity (MT/day, optional)
              </label>
              {statusPill(getFactStatus(facts, "daily_capacity_mt"))}
            </div>
            <input
              id="fact-capacity"
              type="number"
              min={0}
              step="any"
              value={capacityMt}
              onChange={(e) => setCapacityMt(e.target.value)}
              placeholder="e.g. 0.5"
              className="mt-1.5 w-full rounded-xl border border-white/15 bg-[#0D0D0D] px-3.5 py-2.5 text-sm text-white placeholder-[#7D7D7D] focus:border-[#F0A24C]/70 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between gap-2">
            <label htmlFor="fact-activity" className="text-xs font-medium text-[#ADADAD]">
              Primary business activity
            </label>
            {statusPill(getFactStatus(facts, "business_activity"))}
          </div>
          <select
            id="fact-activity"
            value={activity}
            onChange={(e) => setActivity(e.target.value as BusinessActivity)}
            className="mt-1.5 w-full rounded-xl border border-white/15 bg-[#0D0D0D] px-3.5 py-2.5 text-sm text-white focus:border-[#F0A24C]/70 focus:outline-none"
          >
            {ACTIVITIES.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </select>
        </div>

        <fieldset className="rounded-xl border border-white/10 bg-black/25 p-4">
          <legend className="px-1 text-xs font-medium text-[#ADADAD]">
            Special conditions (check any that apply)
          </legend>
          <div className="mt-2 grid gap-3 text-sm sm:grid-cols-2">
            {[
              { id: "cond-eou", checked: isEou, set: setIsEou, label: "100% Export-Oriented Unit (EOU)" },
              { id: "cond-import", checked: importsIngredients, set: setImportsIngredients, label: "Imports commercial food ingredients" },
              { id: "cond-multi", checked: multiState, set: setMultiState, label: "Operates in two or more states" },
              { id: "cond-ecom", checked: sellsOnline, set: setSellsOnline, label: "Sells via e-commerce / online marketplace" },
            ].map((item) => (
              <label key={item.id} htmlFor={item.id} className="flex cursor-pointer items-center gap-2.5 text-[#ADADAD] hover:text-white">
                <input
                  id={item.id}
                  type="checkbox"
                  checked={item.checked}
                  onChange={(e) => item.set(e.target.checked)}
                  className="h-4 w-4 rounded border-white/30 bg-[#0D0D0D] accent-[#F0A24C]"
                />
                <span>{item.label}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <label
          htmlFor="explicit-confirm"
          className="flex cursor-pointer items-start gap-3 rounded-xl border border-[#F0A24C]/30 bg-[#1D1510]/60 p-4 text-sm text-white"
        >
          <input
            id="explicit-confirm"
            type="checkbox"
            checked={explicitConfirm}
            onChange={(e) => {
              setExplicitConfirm(e.target.checked);
              if (validationError) setValidationError(null);
            }}
            className="mt-0.5 h-4 w-4 rounded accent-[#F0A24C]"
          />
          <span>
            I confirm these facts are accurate for this readiness check (guidance only, not a submission).
          </span>
        </label>

        {validationError && (
          <p className="text-xs text-rose-300" role="alert">
            {validationError}
          </p>
        )}

        {error && (
          <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-sm text-rose-200" role="alert">
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4 pt-2">
          <button
            type="submit"
            disabled={isBusy}
            className="ns-cta-glass rounded-full px-6 py-3 text-sm font-medium text-white"
          >
            {isBusy ? "Evaluating rules…" : "Confirm facts & evaluate"}
          </button>
          <button
            type="button"
            onClick={onBackToIntake}
            className="rounded-full border border-white/15 px-5 py-2.5 text-sm text-[#ADADAD] transition hover:border-white/30 hover:text-white"
          >
            Back to intake
          </button>
        </div>
      </form>
    </section>
  );
}
