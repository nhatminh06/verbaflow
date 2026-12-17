# VerbaFlow project guide

VerbaFlow is a local-first, turn-based English↔Spanish speech translator. The browser captures microphone audio only after a user action; a loopback FastAPI service runs local ASR, translation, and speech synthesis. The feature path is implemented. Portfolio presentation and some release qualification remain open.

This file is the single source for the project's current plan, design, evidence, and known limits. The original detailed reports remain available in Git history; results below retain their dates and measurement boundaries.

<a id="portfolio-roadmap"></a>

## Completion roadmap

| Priority | Work | Completion evidence |
|---|---|---|
| 1. Recruiter demo | Record a consented 60–90 second video and capture one screenshot. Show both spoken directions, audible output, Stop/restart, and a clear recovery case. Put them near the top of the README. | A reviewer can understand the working product and its limits in two minutes. |
| 2. Fresh setup and CI | Follow the README on a clean supported machine; record versions, model preparation, command outputs, setup time, and any corrections. Add CI for offline-capable tests, lint, typecheck, and build. | Documented clean install succeeds; CI passes on the default branch. |
| 3. Real-device qualification | Complete the device and accessibility checks below, especially native Safari, permission recovery, disconnect/reconnect, and VoiceOver or NVDA. Record actual outcomes and fix critical defects. | Promised environments pass; unsupported ones are labeled. |
| 4. Distribution decision | Choose source-only or bundled distribution. Resolve license and notice obligations, voice provenance, transitive dependencies, and the repository license before any public release. | The chosen distribution has a reviewed compliance plan and no unresolved blocker. |

Do not add languages, cloud inference, accounts, or deployment to this plan. Complete and present the existing vertical slice first.

<a id="architecture"></a>

## Architecture and design

```text
Browser microphone → AudioWorklet/resampler → 16 kHz PCM16 frames
  → bounded loopback WebSocket → segmentation → faster-whisper ASR
  → final transcript → optional glossary + Marian translation
  → Piper synthesis → browser playback
```

- The worklet maintains resampling state across browser callbacks. Each audio frame is 20 ms: 320 mono samples, 640 little-endian bytes.
- ASR partial text may change. Stable display text is distinct from committed text; translation defaults to final turns, and only final translation can trigger TTS. This avoids speaking stale provisional results.
- Bounded browser buffering, session/frame/duration limits, one-job inference limits, cancellation generations, and explicit cleanup control overload and stale output. Native inference may finish after cancellation, but its late result is suppressed.
- Runtime inference is local. Microphone permission is user-triggered; services bind to loopback. No recording, transcript retention, analytics, or hosted inference is enabled by default.
- Glossary retrieval supports exact, semantic, and hybrid matching. Its measured benefits and failures are reported below.

<a id="protocol"></a>

## Versioned transport contract

WebSocket protocol **v1** sends JSON control/events and separate binary PCM16 audio. The server validates version, origin, host, shape, size, state, session capacity, duration, and frame count. Session messages include start/ready/stop/error/stats; later events distinguish partial/final ASR, translation, terminology evidence, TTS metadata/chunks, and timing traces. The typed implementation is in `backend/src/verbaflow_api/audio/protocol.py` and `frontend/src/types/protocol.ts`; tests exercise malformed and out-of-order input. Do not interpret session activity or provisional text as a completed translation.

<a id="security-privacy"></a>

## Security and privacy boundaries

The application is intended for one local user, not an internet-facing service. The browser sends audio only to the loopback backend after explicit permission. Audio and transcripts remain in memory by default; diagnostic traces contain timings and counts rather than content. Inputs and glossary imports are validated, and resource caps limit local denial of service. These controls were tested and reviewed, but they are not a penetration test or a fresh secret/dependency audit. Do not expose the service to remote clients without a separate threat model.

<a id="final-qualification"></a>

## Current qualification

As of the 2026-11-22 qualification, Chrome automation passed responsive, keyboard-order, permission-denial, and synthetic-microphone checks. Synthetic audio passed through the actual browser capture/worklet/WebSocket path and real local ASR→Marian→Piper in both directions; browser playback started, Stop interrupted it, and restart created a clean session. This establishes pipeline operation, not physical audibility or translation quality.

A tester separately confirmed native Chrome physical microphone input and audible translated speech in both directions. The first Stop test exposed continued audio; after a cancellation fix, the tester confirmed prompt Stop, no resumed sound, and successful restart. These are narrow tester-reported device results. Native Safari, Firefox, broader hardware, and screen-reader behavior remain unverified.

On 2026-12-17, an existing local environment passed `uv run --offline pytest -q` (63 tests, one upstream Starlette/httpx deprecation warning), Ruff check, `npm run test -- --run` (29 tests), ESLint, TypeScript typecheck, and Vite build. The backend commands needed a writable temporary uv cache because the default cache path was blocked by the sandbox. This was not a fresh installation, model download, browser rerun, or physical-device rerun.

**Status:** Portfolio-ready for an accurately labeled private demonstration; engineering qualification conditional; distribution not ready. No demo video or clean-install proof has been recorded.

On 2026-12-17, a client Stop race was corrected: the browser had closed its WebSocket immediately after sending `stop`, discarding the server's final transcript and translation. Stop now closes capture promptly but waits for the server's bounded flush and `stopped` event before socket cleanup. A browser-hook regression and a backend Stop-during-speech test pass. Physical microphone confirmation of this change remains pending.

<a id="m7-performance"></a>

## Evaluation evidence and limits

The versioned `backend/evaluation/` artifacts and pinned fixture manifests support these historical M7 results (2026-11-08, Apple M5 MacBook Air, 24 GB RAM, macOS arm64):

| Evaluation | Recorded result | Boundary |
|---|---|---|
| ASR, 15 licensed recordings | WER median 0.0769; CER median 0.0167; WER p95/max 0.50 | Small mixed English/Spanish sample; not population accuracy. |
| Marian, 25 text pairs per direction | EN→ES BLEU 44.04; ES→EN BLEU 39.21 | BLEU is not a semantic correctness guarantee. |
| Terminology, 12 items | Exact/hybrid recall 0.80; semantic-only recall 0.30 | Hybrid added latency without beating exact on this set. |
| Pipeline replay | Median server final-text→complete-audio 235.5 ms with cached assets/warm-up | Not live microphone→speaker latency; no synchronized one-way network measure. |

Failure review included names, overlapping meeting speech, numerical/time expressions, long clauses, and literary vocabulary. Original M7 voice timings used earlier voices; later LJSpeech/CarlFM voices must not be compared as an equivalent baseline. A first-use model acquisition span is not steady-state inference. Real-world quality, accents/noise, long sessions, and live end-to-end latency need broader measurement.

<a id="device-checklist"></a>

## Manual device checklist

Record browser/OS, mic and output device, tester, date, observed behavior, and PASS/FAIL/UNVERIFIED for each applicable row. Synthetic fixture playback cannot fill a physical-device result.

1. In Chrome and Safari, grant, deny, revoke, and restore microphone permission; confirm actionable recovery and no stuck recording indicator.
2. Speak short English→Spanish and Spanish→English turns. Confirm final source/translation text and audible output; record errors and pronunciation problems.
3. Stop during speech, then restart. Verify silence stays stopped and mic tracks, AudioContext, socket, and session capacity release.
4. Try refresh/tab close, backend disconnect/restart, repeated sessions, and an available external mic disconnect/reconnect.
5. Check headphones and speakers for volume, mute, clipping, and feedback. Speaking during playback should be gated; speech-triggered barge-in is not supported.
6. Check 320/390/768/1440 px and 200% zoom for clipped controls, captions, glossary, and diagnostics.

The 2026-11-22 tester report satisfies only the narrow Chrome bilingual speech and corrected Stop/restart scenarios. Keep other rows unverified until observed.

<a id="accessibility"></a>

## Accessibility

Automated axe semantic checks, Chrome keyboard traversal, five viewport widths, long-text wrapping, and permission-denial recovery passed historically. jsdom axe does not calculate rendered color contrast and automation does not prove screen-reader usability. Manually test keyboard-only flow, visible focus, readable status/error updates, 200% zoom, reduced motion, and VoiceOver or NVDA announcements. Record actual focus order and spoken labels, especially during partial transcript updates.

<a id="licenses"></a>

## Licenses and distribution

Pinned local assets include faster-whisper/CTranslate2, Whisper, Marian EN↔ES, MiniLM, Piper 1.8.0, and hash-verified `en_US-ljspeech-medium` and `es_ES-carlfm-x_low` voices. FLEURS fixture audio is fetched locally and ignored by Git; public examples require attribution. Model weights, recordings, caches, and local databases are not part of the source repository.

Piper is GPL-3.0-or-later, and a bundled distribution needs a concrete corresponding-source/notice plan. The replacement voices have from-scratch/public-domain claims in their model cards, but CarlFM provenance still merits qualified review. Transitive license inventory and the repository's own license choice remain open. Do not describe a downloadable app/container or bundled models/voices as cleared for distribution.

<a id="technical-report"></a>

## Interview summary

The notable engineering work is stateful browser resampling, bounded transport, revision-aware commitment, local model adapters, cancellation-safe playback, and reproducible evaluation with honest timing boundaries. Good explanations to prepare: why 20 ms PCM frames; where frames drop under backpressure; why final-only TTS; what cancellation can and cannot stop; and why a replay timing is not live user-perceived latency.

<a id="milestone-status"></a>

## Milestone status and reproducibility

M1–M7 feature work and automated tests are complete; M8-style release qualification remains conditional. The old milestone-by-milestone reports and corrective chronology are preserved in Git history rather than repeated here. The active work is the completion roadmap above.

From `backend/`: `uv sync --locked --dev`, `uv run verbaflow-prepare-models`, `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`. From `frontend/`: `npm ci`, `npm run test -- --run`, `npm run lint`, `npm run typecheck`, `npm run build`. Run `npm run browser:check` and `npm run browser:synthetic` only where their browser/model prerequisites are available. The README has launch commands. Record exact outcomes instead of copying historical PASS labels.

<a id="integrations"></a>

## Development integrations

Ponytail, Graphify, and UI/UX Pro Max were used during earlier development where available. They are development aids, not runtime or test dependencies. Graphify's code graph is navigation evidence, not runtime proof. Current qualification must come from tests and observed device behavior.
