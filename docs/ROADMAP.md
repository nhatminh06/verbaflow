# VerbaFlow — Complete AI Engineering Roadmap

**Status:** M7 reproducible pipeline evaluation, causal latency profiling, focused TTS warm-up, resource qualification, and reliability tests are complete; project-wide physical microphone/speaker verification remains pending.
**Product:** Local-first, privacy-conscious, near-real-time, two-way speech translation with contextual terminology and speech output.
**Pilot languages:** English ↔ Spanish. Additional languages are deliberately out of scope until validated.
**Primary goal:** Demonstrate applied AI engineering (pretrained models, multimodal pipelines, embeddings/RAG, prompts, evaluation, cost/latency and safety) through a practical product distinct from prior ML infrastructure/agent/OS projects.
**Duration assumption:** 10–12 focused weeks, subject to actual coursework and model/hardware constraints. This is an estimate, not a promised completion date.

## 1. Product promise and scope

A user explicitly starts microphone capture in a browser. VerbaFlow produces a time-stamped transcript, translates it into the selected language and, optionally, plays back the translated speech. A conversation view distinguishes speakers/turns where supported. A domain glossary helps preserve technical terms. The app explains its limitations, records no content by default, and surfaces uncertainties/errors instead of silently hiding them.

### What makes it a serious AI engineering project
- Multiple independently testable model adapters instead of one API call.
- Real-time systems problems: resampling, framing, jitter, backpressure, transcript revisions and end-to-end timing.
- Retrieval-grounded terminology control with explicit no-RAG baseline and measurable tradeoffs.
- Reproducible datasets, held-out comparisons, ablations and failure analysis.
- Consent, local-first runtime, bounded resource use, model licensing and realistic deployment claims.

### Non-goals
- Building or training a foundation model from scratch; autonomous coding/operating-system agents; live human voice cloning; biometrics; emotion identification; surveillance; automatic call recording; a multi-tenant cloud SaaS; a novel translation algorithm without evidence; silently escalating to paid APIs.
- Claiming true simultaneous speech-to-speech translation in M4. Start with **turn-based / chunked near-real-time** interaction. M6 improves revisions and interruption handling.

## 2. Roadmap.sh skill alignment

Reference: https://roadmap.sh/ai-engineer

| Roadmap area | VerbaFlow experience | Milestone |
|---|---|---|
| Pretrained/open-source models | Run and assess ASR, translation, TTS components | M2–M4 |
| Prompt engineering and model selection | Compare language/terminology instructions and model choices | M3, M5, M7 |
| Multimodal AI | Browser audio input and output, speech-to-text and text-to-speech | M1–M4 |
| Embeddings and vector search | Embed domain glossary/term examples; nearest-neighbor retrieval | M5 |
| RAG | Ground translation requests in selected glossary context | M5 |
| Agent/tool calls | Optional bounded glossary suggestion after user approval; NOT required in core low-latency pipeline | Optional, post-M8 |
| AI safety | Consent, retention, privacy, model limitations, injection-aware glossary validation | All |
| AI evaluation and observability | Reproducible metrics, replay traces, structured noncontent telemetry | M2–M8 |
| Cost and latency awareness | CPU/GPU model profiles, timing distributions, optional API-cost comparisons | M7 |

## 3. Suggested architecture

```mermaid
flowchart TD
    A[Browser microphone - explicit consent] --> B[AudioWorklet + streaming resampler]
    B --> C[PCM16 16 kHz / 20 ms frames]
    C --> D[Bounded WebSocket transport]
    D --> E[FastAPI stream coordinator]
    E --> F[Activity indicator / VAD]
    F --> G[ASR adapter - M2]
    G --> H[Incremental transcript + turn state]
    H --> I[Translation adapter - M3]
    J[Glossary + embeddings + retrieval - M5] --> I
    I --> K[Translated subtitle UI]
    I --> L[TTS adapter and playback - M4]
    E --> M[Content-free telemetry + test hooks]
    H --> N[Revision/commit policy - M6]
    N --> I
    M --> O[Benchmark / evaluation runner - M7]
```

**M1 only:** A → B → C → D → E → F and a small metrics view. Boxes labeled M2+ are contracts/future modules, not implementation requirements now.

### Proposed repository map after M1

```text
verbaflow/
├── AGENTS.md
├── README.md
├── .agents/skills/verbaflow-milestone/SKILL.md
├── backend/
│   ├── pyproject.toml
│   ├── src/verbaflow_api/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── audio/{protocol.py,metrics.py,activity.py,session.py}
│   │   └── routes/{health.py,audio_ws.py}
│   └── tests/
├── frontend/
│   ├── package.json
│   ├── src/{components/,audio/,hooks/,types/,App.tsx}
│   └── src/**/*.test.ts
├── docs/{ROADMAP.md,ARCHITECTURE.md,PROTOCOL.md,MILESTONE_STATUS.md,INTEGRATIONS.md}
└── prompts/M01-foundation-and-audio-streaming.md
```

Paths are design targets, not assertions that these files currently exist. M1 Codex may adjust module filenames with a documented rationale.

## 4. Milestones, dependencies and gates

### M1 — Foundation and browser-to-server audio (Week 1)
**Purpose:** Prove reliable browser audio capture and streaming, without inference. Scope: React/TypeScript/Vite app, explicit microphone permission, 16kHz mono PCM16 frame packing, 20ms frames, WebSocket state/handshake, server validation, session boundaries, basic RMS/activity, real-time metrics, cleanup, deterministic tests.

**Acceptance gate:**
- User can start and stop a local browser session; denied permission is handled gracefully.
- Test-generated 48kHz and 44.1kHz input converts to 16kHz mono with expected duration and frame size; frame boundaries remain correct across callback chunks.
- Binary audio frames contain exactly 320 samples × 2 bytes = **640 bytes**; WebSocket protocol has a documented version, start/ready/stop/error/stats events and strict validation.
- UI shows recording/connection/activity state, elapsed time, frame counters, dropped-frame counter, and server-confirmed metrics. Never falsely show text translation.
- Bounded browser buffering, backend resource limits, no audio/content retention or external API calls.
- Automated back/front test, lint/typecheck/build commands pass, or exact environmental blockers are reported; hands-on microphone smoke test is separately described or completed.

**Evidence:** Real outputs of test commands, protocol fixtures, optional screenshot, a reproducible microphone manual checklist, and `docs/MILESTONE_STATUS.md`.

### M2 — Incremental ASR (Week 2)
**Dependency:** M1 stream contract stable.
**Scope:** Pluggable ASR with real available model (e.g., faster-whisper); speech/silence segmentation; partial vs final text event types; timestamps and language metadata; model CPU fallback; content opt-in visibility. Many ASR models are **chunked**, not natively token-streaming—describe them truthfully.
**Gate:** A recorded and live English utterance generates a final transcript; ASR errors/restarts are visible; a small held-out utterance set has computed WER/CER and representative failures; measurements include model warmup and per-chunk processing latency.

### M3 — Two-way text translation (Week 3)
**Dependency:** M2 final transcripts.
**Scope:** English ↔ Spanish, selectable direction and language display; pluggable translation backend; turn IDs, translation events and retries/timeouts; context window boundaries; privacy warnings when hosted services are enabled.
**Gate:** One complete turn translates in either direction with correct event ordering. A fixed held-out parallel-text set reports chrF and/or BLEU, alongside manual examples for terminology, names, numbers, negation and ambiguity. No unsupported claims of human-level translation.

### M4 — Speech output and integrated conversation (Week 4)
**Dependency:** M3 translated text.
**Scope:** Local TTS adapter (e.g., Piper if compatible and appropriately licensed); output audio scheduling; stop/mute/interruption control; selectable source/target languages; a usable two-way **turn-based** demo.
**Gate:** Recorded example and live manual check produce text plus audible translated speech. Playback never starts without user intent and can be stopped. TTS failure does not erase transcript; speech synthesis time, initial playback delay and queue length are recorded.

### M5 — Terminology-aware retrieval (Weeks 5–6)
**Dependency:** M3 baseline quality corpus + translation adapter.
**Scope:** User-imported/edited glossary; schema validation and sanitization; sentence embeddings; local FAISS similarity lookup; context selection with threshold, budget, traceability; compare glossary lookup, retrieval-assisted prompts and no-retrieval baseline.
**Gate:** A separate held-out technical-term evaluation set measures term preservation/recall and translation quality. Clearly report cases where retrieval hurts. No invented sources or unchecked prompt injection from glossary text.

**2026-11-08 implementation note:** Delivered local SQLite glossary CRUD/import/export, exact/semantic/hybrid retrieval, conservative traceable terminology normalization, session revision snapshots, UI controls, and a 12-sample pinned Marian/MiniLM ablation. Exact/hybrid beat baseline on the small corpus; semantic-only recall was 0.30 and hybrid added latency without beating exact. Physical technical-microphone verification remains pending; see `MILESTONE_STATUS.md` and `M5_TERMINOLOGY.md`.

### M6 — Partial revisions and robustness (Weeks 7–8)
**Dependency:** M2–M5 stable event contracts.
**Scope:** ASR hypotheses can change; preserve latest pending text separately from committed text; decide when translation is safe to display or speak; cancellation/interrupt handling; jitter/queue bound tests; bounded recovery on dropped connections.
**Gate:** Deterministic replay of revised partial transcripts cannot leave contradictory committed utterances or duplicate spoken audio. Measure commit delay and revision error rate against naive immediate translation and final-only translation.

**2026-11-08 implementation note:** Delivered word-level two-hypothesis display stabilization, bounded coalescing, opt-in whole-result provisional translation, final-only TTS enforcement, typed UI/protocol revisions, fast/paced replay, and bilingual real-model event logs. Stabilization increased time to a stable label and adaptive coalescing did not trigger under paced load, so fixed cadence and final-only translation remain defaults. See `M6_STREAMING.md`.

### M7 — Evaluation and optimization (Weeks 9–10)
**Dependency:** Fully integrated M1–M6.
**Scope:** Versioned datasets with licenses, model configs and seeds; offline replay; WER/CER, chrF/BLEU and optional human review, term preservation, failure categories, p50/p95 response times, dropped-frame and recovery behavior, memory/CPU/GPU footprint, and cost (if applicable). Ablations: baseline vs glossary retrieval vs revision-aware policy.
**Gate:** A report with actual measurements, confidence/variability where appropriate, reproducible scripts, CPU/GPU details, and at least five manually analyzed failures. Measure wall-clock phases with monotonic clocks; **do not claim one-way network delay without clock synchronization**.

**2026-11-08 implementation note:** Delivered content-free stage traces, a pinned 15-recording ASR→MT→TTS benchmark, directional translation and terminology reruns, CPU/RSS profiling, five-case failure analysis, concurrency/cleanup qualification, and a measured session-start Piper warm-up. The earlier five-second span included first asset download/model load; server delivery is now reported separately from client playback. See `M7_PERFORMANCE.md`.

### M8 — Portfolio-ready release (Weeks 11–12)
**Dependency:** Evaluation report complete.
**Scope:** README, architecture and threat model; integration tests and CI; dependency audit, licensing and voice provenance; API resource caps; accessible UI; demo video; setup instructions; public examples with consent; local Docker option only if needed.
**Gate:** Fresh local install works via documented steps, all required tests pass, video demonstrates a realistic success and failure case, and benchmark claims are traceable to artifacts. Repo remains private unless owner explicitly changes it.

**2026-11-08 qualification note:** Automated code, browser, offline-model, security, and real-model replay gates pass. Physical microphone/speaker, screen-reader, and recorded-video gates remain unverified. Distribution is not ready because current Piper voice licensing is unresolved; publication remains unauthorized. See `M8_RELEASE_QUALIFICATION.md` and `MILESTONE_STATUS.md`.

## 5. Cross-cutting technical contracts

### Audio
- Browser source sample rate is variable (often 48kHz, sometimes 44.1kHz); do not assume 16kHz input from `getUserMedia`.
- Process audio in an **AudioWorklet**, with a stateful resampler and PCM16 encoding; send fixed 20ms frames to the WebSocket.
- M1 output contract: 16,000 samples/s × 0.020 s = 320 samples = 640 bytes per mono PCM16 frame, little-endian.
- Maintain resampler phase and frame remainder across AudioWorklet callbacks. Validate silence, clipping, sine-wave frequency, duration and disconnect behavior.
- Basic M1 amplitude threshold = **activity indicator**, not robust voice or speaker detection. Later VAD upgrades must be measured.

### Streaming and privacy
- M1 runtime is loopback-only. No remote origin or cross-site WebSocket may quietly access mic data. Browser must expose active recording, permission denial, errors, and explicit stop.
- Send JSON control messages separately from binary audio; reject invalid control versions and malformed frame lengths. Cap session duration, message size, number of concurrent sessions, and outgoing browser buffer.
- Never store raw audio or log its content by default. Later model/hosted API options are explicitly opt-in and documented.
- Measure client RTT via application ping/echo rather than subtracting unsynchronized browser/server timestamps.

### Model and evaluation hygiene
- Treat local availability as a prerequisite: user may have limited GPU VRAM; test CPU and quantized options, keep runtime models swappable.
- Track model version, source, license, quantization, test dataset, split, time, and whether processing was local or paid/hosted.
- Hold out at least some terminology and speakers for evaluation; avoid tuning directly on reported test examples.
- Evaluate failure modes: background noise, accented speech, names, numbers, negation, speaker overlap, long pauses, ambiguous terms, model timeouts.
- Privacy and accessibility are requirements, not stretch achievements.

## 6. Reporting template after every milestone

```markdown
# Milestone N — Status
Status: PASS | PARTIAL | BLOCKED
Date:
Implementation commit/hash (if present):
Scope delivered:
Files changed:
Commands run with exact results:
Acceptance checklist and evidence:
Manual verification (not done / done and conditions):
Actual performance measurements (method and limitations):
Ponytail / Graphify (availability and confirmed usage):
Known defects and risks:
Out-of-scope work consciously deferred:
Next milestone prerequisites:
```

## 7. Technical resources (selectively, verify at implementation time)

- AI engineering learning map: https://roadmap.sh/ai-engineer
- Browser microphone permission and secure contexts: https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia
- Browser low-latency audio worklets: https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet
- ASR candidate: https://github.com/SYSTRAN/faster-whisper
- Speech translation research/reference: https://github.com/facebookresearch/seamless_communication
- Embeddings candidate: https://www.sbert.net/
- Local vector search: https://github.com/facebookresearch/faiss
- Reference ASR datasets: https://commonvoice.mozilla.org/ (review current language availability, license, and terms before using)
- Agent skill authoring and local paths: https://learn.chatgpt.com/docs/build-skills

## 8. Decision log

- **2026-11-08:** Chosen VerbaFlow as a distinct applied AI portfolio project; English–Spanish pilot, local-first, staged milestones, no M1 model.
- **2026-11-08:** M1 transport 16kHz mono PCM16 × 20ms selected to make decoding and testing simple.
- **2026-11-08:** Ponytail and Graphify are requested but cannot be assumed available in the agent environment; verify on execution.

