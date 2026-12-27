import { ChangeEvent, FormEvent, useMemo, useRef, useState } from "react";
import {
  ExtractedCandidateFact,
  SupportedLanguage,
  UploadedDocumentResponse,
} from "../api/client";

interface IntakeProps {
  initialText?: string;
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  onSubmitDescription: (text: string, origin: "typed" | "speech") => Promise<void>;
  documents: UploadedDocumentResponse[];
  extractedFacts: ExtractedCandidateFact[];
  onUploadDocument: (file: File) => Promise<void>;
  onProcessDocument: (documentId: string) => Promise<void>;
  onDeleteDocument: (documentId: string) => Promise<void>;
  onContinueToConfirm: () => void;
  isBusy: boolean;
  error: string | null;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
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
  documents,
  extractedFacts,
  onUploadDocument,
  onProcessDocument,
  onDeleteDocument,
  onContinueToConfirm,
  isBusy,
  error,
}: IntakeProps) {
  const [text, setText] = useState(initialText);
  const [origin, setOrigin] = useState<"typed" | "speech">("typed");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [speechMessage, setSpeechMessage] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const speechCtor = useMemo(() => {
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
  }, []);

  function startRecording() {
    if (!speechCtor) {
      setSpeechMessage(
        "Browser voice recognition is not available in this browser. Please type your business description below.",
      );
      return;
    }
    try {
      const rec = new speechCtor();
      rec.lang = language === "hi" ? "hi-IN" : "en-IN";
      rec.continuous = false;
      rec.interimResults = true;
      rec.onresult = (ev) => {
        let transcript = "";
        for (let i = 0; i < ev.results.length; i += 1) {
          transcript += ev.results[i][0].transcript + " ";
        }
        setText(transcript.trim());
        setOrigin("speech");
        setValidationError(null);
      };
      rec.onerror = (ev) => {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          setSpeechMessage("Microphone permission denied. Please allow mic access or type your description.");
        } else {
          setSpeechMessage(`Voice input error (${ev.error}). You can retry or type manually.`);
        }
        setIsRecording(false);
      };
      rec.onend = () => {
        setIsRecording(false);
      };
      recognitionRef.current = rec;
      setSpeechMessage("Listening… speak clearly, then review and edit the transcript before submitting.");
      setIsRecording(true);
      rec.start();
    } catch {
      setIsRecording(false);
      setSpeechMessage("Unable to start microphone recording. Please type your description below.");
    }
  }

  function stopRecording() {
    recognitionRef.current?.stop();
    setIsRecording(false);
    setSpeechMessage("Recording stopped. Review and edit the transcript before submitting.");
  }

  async function handleFileSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const allowed = ["application/pdf", "image/png", "image/jpeg", "image/jpg"];
    if (!allowed.includes(file.type)) {
      setUploadError("Unsupported file type. Only PDF, PNG, and JPEG files are allowed.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setUploadError("File exceeds the 5 MB limit.");
      return;
    }
    setUploadError(null);
    await onUploadDocument(file);
  }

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
    await onSubmitDescription(cleaned, origin);
  }

  return (
    <div className="space-y-6">
      <section className="ns-card rounded-2xl p-6 sm:p-8">
        <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
          Step 1 · Intake
        </p>
        <h1 className="mt-2 text-2xl font-medium tracking-tight text-white sm:text-3xl">
          Tell us about your food business
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#ADADAD]">
          Speak or type your products, expected or actual annual turnover, and daily production capacity.
          All extracted details remain <strong className="text-white">proposed</strong> until you confirm them.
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

          {/* Voice Input Panel */}
          <div className="rounded-xl border border-white/10 bg-black/25 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-[#F0A24C]">
                  Voice input
                </p>
                <p className="mt-0.5 text-xs text-[#ADADAD]">
                  Uses browser-native Web Speech API (no paid API). Transcript stays editable.
                </p>
              </div>
              <div className="flex items-center gap-2">
                {!isRecording ? (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={startRecording}
                    className="rounded-full border border-[#F0A24C]/50 bg-[#1D1510] px-4 py-2 text-xs font-medium text-[#F6C98F] transition hover:border-[#F0A24C]"
                  >
                    Start voice input
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={stopRecording}
                    className="rounded-full border border-rose-400/60 bg-rose-500/20 px-4 py-2 text-xs font-medium text-rose-200"
                  >
                    Stop recording
                  </button>
                )}
                {text && (
                  <button
                    type="button"
                    onClick={() => {
                      setText("");
                      setOrigin("typed");
                      setSpeechMessage(null);
                    }}
                    className="rounded-full border border-white/15 px-3 py-2 text-xs text-[#ADADAD] hover:text-white"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>
            {!speechCtor && (
              <p className="mt-2 text-xs text-[#ADADAD]" role="status">
                Voice recognition is unavailable in this browser. Typed input works as the fallback.
              </p>
            )}
            {speechMessage && (
              <p className="mt-2 text-xs text-[#F6C98F]" role="status">
                {speechMessage}
              </p>
            )}
          </div>

          <div>
            <label htmlFor="business-description" className="block text-xs font-medium text-[#ADADAD]">
              Business description {origin === "speech" && <span className="text-[#F0A24C]">(from voice — review before submitting)</span>}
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
                    setOrigin("typed");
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
              {isBusy ? "Extracting proposed facts…" : "Extract & review facts"}
            </button>
            <span className="text-xs text-[#ADADAD]">
              Do not enter Aadhaar or PAN numbers.
            </span>
          </div>
        </form>
      </section>

      {/* Supporting Document Upload Panel */}
      <section className="ns-card rounded-2xl p-6 sm:p-8">
        <p className="text-xs font-medium uppercase tracking-widest text-[#F0A24C]">
          Optional · Document extraction
        </p>
        <h2 className="mt-1 text-lg font-medium text-white">
          Upload a supporting document (PDF, PNG, JPEG · max 5 MB)
        </h2>
        <p className="mt-1 text-xs text-[#ADADAD]">
          Uploaded files are processed locally to propose candidate facts only. They are never legally verified or submitted to FSSAI.
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <label className="cursor-pointer rounded-full border border-white/20 bg-white/5 px-4 py-2 text-xs font-medium text-white transition hover:border-[#F0A24C]/50">
            <span>Choose file</span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={(e) => void handleFileSelect(e)}
              className="sr-only"
            />
          </label>
          <span className="text-xs text-[#ADADAD]">Do not upload Aadhaar or PAN cards.</span>
        </div>

        {uploadError && (
          <p className="mt-3 text-xs text-rose-300" role="alert">
            {uploadError}
          </p>
        )}

        {documents.length > 0 && (
          <ul className="mt-4 space-y-3">
            {documents.map((doc) => (
              <li key={doc.id} className="rounded-xl border border-white/10 bg-black/25 p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-white">{doc.filename}</p>
                    <p className="text-[#ADADAD]">
                      {(doc.size_bytes / 1024).toFixed(1)} KB · Status: <span className="text-[#F6C98F]">{doc.status}</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void onProcessDocument(doc.id)}
                      className="rounded-full border border-[#F0A24C]/45 bg-[#1D1510] px-3 py-1 text-[#F6C98F] hover:border-[#F0A24C]"
                    >
                      Extract facts
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void onDeleteDocument(doc.id)}
                      className="rounded-full border border-rose-500/35 px-3 py-1 text-rose-300 hover:bg-rose-500/10"
                    >
                      Remove
                    </button>
                  </div>
                </div>
                {doc.error_message && (
                  <p className="mt-2 text-rose-200">{doc.error_message}</p>
                )}
                {doc.text_preview && (
                  <pre className="mt-2 max-h-28 overflow-auto whitespace-pre-wrap rounded-lg border border-white/10 bg-[#0D0D0D] p-2.5 text-[11px] text-[#ADADAD]">
                    {doc.text_preview}
                  </pre>
                )}
              </li>
            ))}
          </ul>
        )}

        {extractedFacts.length > 0 && (
          <div className="mt-5 rounded-xl border border-[#F0A24C]/25 bg-[#1D1510]/35 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-medium text-white">
                Extracted candidate facts ({extractedFacts.length}) — not confirmed yet
              </p>
              <button
                type="button"
                onClick={onContinueToConfirm}
                className="text-xs font-medium text-[#F0A24C] hover:underline"
              >
                Review &amp; confirm facts →
              </button>
            </div>
            <ul className="mt-3 space-y-2 text-xs">
              {extractedFacts.map((ef, idx) => (
                <li key={`${ef.key}-${idx}`} className="rounded-lg border border-white/10 bg-black/30 p-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-white">
                      {ef.key}: {ef.value === null ? "Ambiguous" : String(ef.value)}
                    </span>
                    <span className="text-[#ADADAD]">
                      {ef.origin} · {ef.status} · {ef.confidence}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#ADADAD]">Evidence: “{ef.evidence}”</p>
                  {ef.ambiguity_note && (
                    <p className="mt-1 text-[11px] text-[#F6C98F]">{ef.ambiguity_note}</p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}
