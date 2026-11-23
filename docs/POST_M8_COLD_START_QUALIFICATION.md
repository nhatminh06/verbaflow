# Post-M8 cold-start corrective qualification

Date: 2026-11-08. Scope is the M8 release candidate only; no M9 work, deployment, push, or publication occurred. The workspace is not a Git repository.

## Root cause and correction

The prior 20-second translation timer covered semaphore queueing, Marian snapshot/tokenizer/model initialization, and generation. A slow first load was therefore reported incorrectly as `inference_timeout`. The coordinator now has three bounded phases: queue acquisition (20 seconds), model preparation (60 seconds), and inference (20 seconds). Model preparation remains lazy and single-flight per direction; it resolves the pinned snapshot, then loads tokenizer and model locally. Timed-out native work retains the semaphore until it actually exits, and generation/close checks suppress late results.

Lifecycle is explicit: `unloaded`/`error` → `translation_model_loading` → `ready`, or `model_load_timeout`/`model_load_failed`. `translation_model_load` traces report total coordinator duration plus cache lookup, tokenizer load, model load, and queue wait. Inference failures do not incorrectly mark a ready model unavailable.

## Evidence

| Check | Result |
|---|---|
| backend tests | PASS: 63 tests, including concurrent single-flight loading |
| Ruff check/format | PASS / PASS |
| frontend tests | PASS: 28 tests |
| ESLint / TypeScript / build | PASS / PASS / PASS |
| deterministic cold lifecycle | PASS: loading → ready → final, phase metrics present |
| load timeout | PASS: `model_load_timeout`, no inference call or stale final after native load exits |
| load failure and retry | PASS: explicit failure, second load succeeds |
| real cached/offline EN→ES cold replay | PASS: coordinator load 2,209 ms; cache 0 ms, tokenizer 143 ms, model 148 ms; inference 95 ms; TTS 88 ms; stopped cleanly |
| same-process EN→ES warm replay | PASS: no load event; inference 81 ms; TTS 56 ms; stopped cleanly |
| real cached/offline ES→EN cold replay | PASS: load 179 ms; cache 0 ms, tokenizer 48 ms, model 129 ms; inference 144 ms; TTS 203 ms; stopped cleanly |
| real isolated offline missing cache | PASS: `unloaded` → `error`, `LocalEntryNotFoundError`; no hosted fallback |

The EN→ES phase components exclude one-time Python/Transformers import overhead; the coordinator duration includes it and is the correct end-to-end preparation figure. Replay artifacts were written under `/private/tmp` and are not committed because they contain transcript/translation content.

## Assessment

Cold cached Marian initialization and first-session reliability: **PASS** on this environment. Model preparation is intentionally lazy instead of automatic at server startup: explicit language may not match detected speech, loading both directions increases startup memory/latency, and `verbaflow-prepare-models` remains the operator-controlled acquisition/readiness path. First use is nevertheless truthful and bounded.

Overall release remains **PARTIAL**: physical microphone/speaker and screen-reader checks remain unverified, and distribution remains blocked by the existing GPL packaging/compliance and qualified license-review items. Voice choices and their evidence are unchanged.
