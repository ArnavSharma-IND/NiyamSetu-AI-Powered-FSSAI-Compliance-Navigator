# NiyamSetu — Project Rules

These rules govern every phase of development for **NiyamSetu** (EY Techathon 7.0, Challenge III).

- **Scope:** FSSAI registration/licence readiness for one fictional small food manufacturer.
- **No government submission or approval claims:** Never submit to government, claim approval, or give legal advice.
- **Decision boundary:** Only confirmed facts reach the rule engine. Only the rule engine decides. Speech, OCR, and any optional language model may propose facts or rephrase output, never conclude.
- **No invented rules:** Never invent a threshold, rule, document requirement, or source. Use `data/` only; if something is absent or unclear, return `unresolved` and tell the user explicitly.
- **No paid APIs / synthetic data only:** Do not call paid external APIs. Use synthetic/fictional data only. Do not collect Aadhaar or PAN numbers.
- **Scoped changes:** Change only files needed for the current phase. Do not rewrite working code. Leave existing `data/` files untouched unless the current phase explicitly instructs otherwise.
- **Phase gate:** End each phase with a completion report covering: files changed, commands run, test output, assumptions, and open issues. Then stop and wait for review before starting the next phase.
