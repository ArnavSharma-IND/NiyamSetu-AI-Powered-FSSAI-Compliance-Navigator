import { useState, FormEvent } from "react";
import { BridgeMark } from "../components/BridgeMark";

interface LandingProps {
  onStartIntake: (initialDescription?: string) => void;
  apiHealthy: boolean | null;
  hasActiveSession: boolean;
  onDeleteRequest: () => void;
  isBusy: boolean;
}

export function Landing({
  onStartIntake,
  apiHealthy,
  hasActiveSession,
  onDeleteRequest,
  isBusy,
}: LandingProps) {
  const [quickText, setQuickText] = useState("");
  const [quickError, setQuickError] = useState<string | null>(null);

  function handleQuickSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = quickText.trim();
    if (!trimmed) {
      setQuickError("Please describe your food business first (or click Check my readiness).");
      return;
    }
    setQuickError(null);
    onStartIntake(trimmed);
  }

  return (
    <div className="relative overflow-hidden bg-[#0D0D0D] text-white">
      {/* Subtle amber ambient glow */}
      <div
        className="pointer-events-none absolute -top-40 right-0 h-[520px] w-[520px] rounded-full opacity-20 blur-[120px]"
        style={{ background: "radial-gradient(circle, #F0A24C 0%, transparent 70%)" }}
        aria-hidden="true"
      />

      {/* Top Navigation */}
      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-5 py-6 sm:px-8">
        <a href="#top" className="flex items-center gap-2.5 text-white no-underline">
          <BridgeMark className="h-8 w-8" />
          <span className="text-lg font-medium tracking-tight">niyamsetu</span>
        </a>
        <div className="flex items-center gap-3 text-xs">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${
              apiHealthy === true
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : apiHealthy === false
                  ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                  : "border-white/10 bg-white/5 text-[#ADADAD]"
            }`}
            role="status"
            aria-live="polite"
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                apiHealthy === true
                  ? "bg-emerald-400"
                  : apiHealthy === false
                    ? "bg-rose-400"
                    : "bg-[#F0A24C]"
              }`}
            />
            {apiHealthy === true
              ? "API ready"
              : apiHealthy === false
                ? "API offline"
                : "Checking API"}
          </span>
        </div>
      </header>

      {/* Hero Section */}
      <main id="top" className="relative z-10 mx-auto max-w-6xl px-5 pb-20 pt-8 sm:px-8 sm:pt-14">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          {/* Left CTA Column */}
          <div className="lg:col-span-6">
            <div className="ns-pill ns-anim-rise inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-medium">
              <span aria-hidden="true">✦</span>
              <span>Know your approval path</span>
            </div>

            <h1 className="ns-anim-rise ns-anim-delay-1 mt-6 text-4xl font-medium leading-[1.08] tracking-tight text-white sm:text-5xl lg:text-[56px]">
              Know the rule.
              <br />
              Confirm the facts.
            </h1>

            <p className="ns-anim-rise ns-anim-delay-2 mt-5 max-w-lg text-base leading-relaxed text-[#ADADAD] sm:text-lg">
              Tell us about your food business in Hindi or English. See your FSSAI readiness path
              and prepare a draft. Nothing is submitted.
            </p>

            <div className="ns-anim-rise ns-anim-delay-3 mt-8 flex flex-wrap items-center gap-4">
              <button
                type="button"
                disabled={isBusy}
                onClick={() => onStartIntake()}
                className="ns-cta-glass rounded-full px-7 py-3.5 text-sm font-medium text-white"
              >
                {isBusy ? "Starting session…" : "Check my readiness"}
              </button>
              <a
                href="#how-it-works"
                className="text-sm text-[#ADADAD] underline-offset-4 transition hover:text-white hover:underline"
              >
                How it works
              </a>
            </div>

            <p className="mt-5 text-xs text-[#ADADAD]">
              Readiness guidance only, not an approval. Uses synthetic data only.
            </p>
          </div>

          {/* Right 3D-Tilted Sample Readiness Pack Panel */}
          <div className="ns-anim-rise ns-anim-delay-2 lg:col-span-6">
            <div className="ns-sample-panel rounded-2xl p-5 sm:p-6">
              <div className="flex items-center justify-between border-b border-white/10 pb-3">
                <div className="flex items-center gap-2">
                  <BridgeMark className="h-5 w-5" />
                  <span className="text-xs font-medium text-white">Readiness pack preview</span>
                </div>
                <span className="rounded-full border border-[#F0A24C]/40 bg-[#1D1510] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-[#F0A24C]">
                  Sample
                </span>
              </div>

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-white/10 bg-black/30 p-3.5">
                  <p className="text-[11px] font-medium uppercase tracking-wider text-[#ADADAD]">
                    Business facts
                  </p>
                  <dl className="mt-3 space-y-2.5 text-xs">
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#ADADAD]">Products</dt>
                      <dd className="text-white">Packaged snacks</dd>
                    </div>
                    <div className="flex justify-between gap-2 rounded-md border border-[#F0A24C]/35 bg-[#F0A24C]/10 px-2 py-1">
                      <dt className="text-[#F6C98F]">Turnover</dt>
                      <dd className="font-medium text-[#F0A24C]">₹1.20 Cr</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#ADADAD]">Capacity</dt>
                      <dd className="text-white">300 kg/day</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#ADADAD]">State</dt>
                      <dd className="text-white">Madhya Pradesh</dd>
                    </div>
                  </dl>
                </div>

                <div className="rounded-xl border border-white/10 bg-black/30 p-3.5">
                  <p className="text-[11px] font-medium uppercase tracking-wider text-[#ADADAD]">
                    Readiness pack
                  </p>
                  <div className="mt-3 space-y-2.5 text-xs">
                    <div>
                      <span className="text-[#ADADAD]">Pathway</span>
                      <p className="mt-0.5 font-medium text-white">REGISTRATION</p>
                    </div>
                    <div className="space-y-1 text-[11px]">
                      <div className="flex items-center justify-between text-[#ADADAD]">
                        <span>Form A declaration</span>
                        <span className="text-emerald-300">Applicable</span>
                      </div>
                      <div className="flex items-center justify-between text-[#ADADAD]">
                        <span>Extra portal uploads</span>
                        <span className="text-[#F0A24C]">Unresolved</span>
                      </div>
                    </div>
                    <div className="border-t border-white/10 pt-2 text-[11px] text-[#ADADAD]">
                      Source: <span className="text-white">SRC-003 (13 Mar 2026)</span>
                    </div>
                  </div>
                </div>
              </div>
              <p className="mt-3 text-[11px] text-[#ADADAD]">
                Illustrative sample only. Real outputs are computed exclusively from your confirmed facts by the deterministic rule engine.
              </p>
            </div>
          </div>
        </div>

        {/* How It Works */}
        <section id="how-it-works" className="mt-24 border-t border-white/10 pt-14">
          <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
            How it works
          </p>
          <h2 className="mt-2 text-2xl font-medium tracking-tight text-white sm:text-3xl">
            Every verdict stays traceable to an official clause.
          </h2>
          <div className="mt-8 grid gap-5 sm:grid-cols-3">
            {[
              {
                step: "01",
                title: "Describe your business",
                desc: "Enter your products, turnover, and daily capacity in English or Hindi. Extracted values start as proposed.",
              },
              {
                step: "02",
                title: "Confirm every fact",
                desc: "Review, edit, or resolve conflicts before anything reaches the rule engine. Unconfirmed facts never decide.",
              },
              {
                step: "03",
                title: "Inspect pathway & checklist",
                desc: "See the deterministic FSSAI pathway, source ID, effective date, unresolved ambiguity alerts, and document list.",
              },
            ].map((item) => (
              <div key={item.step} className="ns-card rounded-2xl p-6">
                <span className="text-xs font-medium text-[#F0A24C]">{item.step}</span>
                <h3 className="mt-2 text-lg font-medium text-white">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#ADADAD]">{item.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Official Sources & Trust */}
        <section id="trust" className="mt-16 grid gap-5 lg:grid-cols-2">
          <div className="ns-card rounded-2xl p-6">
            <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
              Official sources
            </p>
            <h3 className="mt-2 text-lg font-medium text-white">Grounded in primary FSSAI documents</h3>
            <p className="mt-2 text-sm text-[#ADADAD]">
              Rules reference archived PDFs from official government portals only. Unresolved legal interactions trigger safe escalation instead of guesses.
            </p>
            <div className="mt-4 flex flex-wrap gap-3 text-sm">
              <a
                href="https://www.fssai.gov.in"
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-white/15 px-4 py-1.5 text-white transition hover:border-[#F0A24C]/60 hover:text-[#F0A24C]"
              >
                fssai.gov.in ↗
              </a>
              <a
                href="https://foscos.fssai.gov.in"
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-white/15 px-4 py-1.5 text-white transition hover:border-[#F0A24C]/60 hover:text-[#F0A24C]"
              >
                foscos.fssai.gov.in ↗
              </a>
            </div>
          </div>

          <div className="ns-card rounded-2xl p-6">
            <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
              Trust &amp; privacy
            </p>
            <h3 className="mt-2 text-lg font-medium text-white">Guidance only, never submitted</h3>
            <ul className="mt-2 space-y-1.5 text-sm text-[#ADADAD]">
              <li>• Never submits applications to FSSAI or FoSCoS.</li>
              <li>• Never claims government approval or gives legal advice.</li>
              <li>• Do not enter Aadhaar, PAN, or real personal documents.</li>
              <li>• Delete your session data at any time.</li>
            </ul>
          </div>
        </section>
      </main>

      {/* Footer with Quick Intake Field */}
      <footer className="relative z-10 border-t border-white/10 bg-[#0D0D0D] pt-14">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <div className="flex items-center gap-2.5">
                <BridgeMark className="h-7 w-7" />
                <span className="text-lg font-medium text-white">niyamsetu</span>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-[#ADADAD]">
                NiyamSetu ties every conclusion to a source,
                <br />
                so you know why before you act.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-6 text-sm sm:grid-cols-3 lg:col-span-4">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-white">Product</p>
                <ul className="mt-3 space-y-2 text-[#ADADAD]">
                  <li>
                    <button type="button" onClick={() => onStartIntake()} className="hover:text-white">
                      Check readiness
                    </button>
                  </li>
                  <li>
                    <a href="#how-it-works" className="hover:text-white">
                      How it works
                    </a>
                  </li>
                </ul>
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-white">Official sources</p>
                <ul className="mt-3 space-y-2 text-[#ADADAD]">
                  <li>
                    <a href="https://www.fssai.gov.in" target="_blank" rel="noreferrer" className="hover:text-white">
                      FSSAI
                    </a>
                  </li>
                  <li>
                    <a href="https://foscos.fssai.gov.in" target="_blank" rel="noreferrer" className="hover:text-white">
                      FoSCoS
                    </a>
                  </li>
                </ul>
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-white">Trust</p>
                <ul className="mt-3 space-y-2 text-[#ADADAD]">
                  <li>
                    <a href="#trust" className="hover:text-white">
                      Privacy &amp; limits
                    </a>
                  </li>
                  <li>
                    <button
                      type="button"
                      disabled={!hasActiveSession}
                      onClick={onDeleteRequest}
                      className="hover:text-rose-300 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      Delete my data
                    </button>
                  </li>
                </ul>
              </div>
            </div>

            <div className="lg:col-span-4">
              <label htmlFor="quick-business-desc" className="block text-xs font-medium uppercase tracking-wider text-white">
                Describe your business
              </label>
              <form onSubmit={handleQuickSubmit} className="mt-3 flex items-center gap-2">
                <input
                  id="quick-business-desc"
                  type="text"
                  value={quickText}
                  onChange={(e) => {
                    setQuickText(e.target.value);
                    if (quickError) setQuickError(null);
                  }}
                  placeholder="I make packaged snacks..."
                  className="w-full rounded-full border border-white/15 bg-[#141210] px-4 py-2.5 text-sm text-white placeholder-[#7D7D7D] focus:border-[#F0A24C]/70 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={isBusy}
                  aria-label="Start readiness check with description"
                  className="ns-cta-glass flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white"
                >
                  →
                </button>
              </form>
              {quickError && <p className="mt-2 text-xs text-rose-300">{quickError}</p>}
              <p className="mt-2 text-xs text-[#ADADAD]">Used only for this session.</p>
            </div>
          </div>

          <div className="mt-12 text-center text-xs text-[#ADADAD]">
            © 2026 NiyamSetu · Readiness guidance only, not an approval.
          </div>
        </div>

        {/* Giant thin sinking wordmark */}
        <div
          className="ns-wordmark mt-6 overflow-hidden whitespace-nowrap text-center text-[18vw] leading-[0.76] sm:text-[15vw]"
          aria-hidden="true"
        >
          NiyamSetu
        </div>
      </footer>
    </div>
  );
}
