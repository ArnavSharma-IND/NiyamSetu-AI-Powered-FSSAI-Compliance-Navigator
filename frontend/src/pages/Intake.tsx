import { FormEvent, useState } from "react";
import { SupportedLanguage } from "../api/client";

interface IntakeProps {
  initialText?: string;
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  onSubmitDescription: (text: string) => Promise<void>;
  isBusy: boolean;
  error: string | null;
}

const EXAMPLES = [
  "I manufacture packaged snacks with annual turnover 1.2 crore and capacity 300 kg/day.",
  "We run a spice blending unit with turnover 8 crore and capacity 1.2 MT/day.",
  "Dairy unit with turnover 95 lakh and handling 60000 litres per day.",
];

export function Intake({
  initialText = "",
  language,
  onLanguageChange,
  onSubmitDescription,
  isBusy,
  error,
}: IntakeProps) {
  const [text, setText] = useState(initialText);
  const [validationError, setValidationError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = text.trim();
    if (!cleaned) {
      setValidationError("Please enter a short description of your food business before continuing.");
      return;
    }
    if (cleaned.length < 5) {
      setValidationError("Please add a bit more detail (for example, products and annual turnover).");
      return;
    }
    setValidationError(null);
    await onSubmitDescription(cleaned);
  }

  return (
    <section className="ns-card rounded-2xl p-6 sm:p-8">
      <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
        Step 1 · Intake
      </p>
      <h1 className="mt-2 text-2xl font-medium tracking-tight text-white sm:text-3xl">
        Tell us about your food business
      </h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#ADADAD]">
        Type your products, expected or actual annual turnover, and daily production capacity.
        All extracted details are marked <strong className="text-white">proposed</strong> until you confirm them.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        <div>
          <label htmlFor="session-language" className="block text-xs font-medium text-[#ADADAD]">
            Preferred language
          </label>
          <select
            id="session-language"
            value={language}
            onChange={(e) => onLanguageChange(e.target.value as SupportedLanguage)}
            className="mt-1.5 w-full max-w-xs rounded-xl border border-white/15 bg-[#0D0D0D] px-3.5 py-2.5 text-sm text-white focus:border-[#F0A24C]/70 focus:outline-none"
          >
            <option value="en">English</option>
            <option value="hi">Hindi (हिन्दी)</option>
            <option value="mixed">Mixed (Hindi + English)</option>
          </select>
        </div>

        <div>
          <label htmlFor="business-description" className="block text-xs font-medium text-[#ADADAD]">
            Business description
          </label>
          <textarea
            id="business-description"
            rows={4}
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              if (validationError) setValidationError(null);
            }}
            placeholder="Example: I manufacture packaged snacks with annual turnover 1.2 crore and capacity 0.3 MT/day."
            className="mt-1.5 w-full rounded-xl border border-white/15 bg-[#0D0D0D] p-4 text-sm text-white placeholder-[#7D7D7D] focus:border-[#F0A24C]/70 focus:outline-none"
          />
          {validationError && (
            <p className="mt-2 text-xs text-rose-300" role="alert">
              {validationError}
            </p>
          )}
        </div>

        <div>
          <p className="text-xs text-[#ADADAD]">Try a fictional example:</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {EXAMPLES.map((ex, i) => (
              <button
                key={ex}
                type="button"
                onClick={() => {
                  setText(ex);
                  setValidationError(null);
                }}
                className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-left text-xs text-[#ADADAD] transition hover:border-[#F0A24C]/40 hover:text-white"
              >
                Example {i + 1}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div
            className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-sm text-rose-200"
            role="alert"
          >
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4 pt-2">
          <button
            type="submit"
            disabled={isBusy}
            className="ns-cta-glass rounded-full px-6 py-3 text-sm font-medium text-white"
          >
            {isBusy ? "Extracting proposed facts…" : "Extract & review facts"}
          </button>
          <span className="text-xs text-[#ADADAD]">
            Do not enter Aadhaar or PAN numbers.
          </span>
        </div>
      </form>
    </section>
  );
}
