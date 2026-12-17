# VerbaFlow

**Next steps:** [Portfolio completion roadmap](docs/ROADMAP.md#portfolio-roadmap) — demo, fresh-install proof, CI, device/accessibility qualification, and distribution decision.

VerbaFlow is a local-first English–Spanish speech translation prototype. A user-authorized browser microphone streams fixed 20 ms PCM16 frames to a loopback FastAPI service; local faster-whisper, Marian, and Piper models return evolving captions, committed translations, and spoken output. Audio and text stay in memory: there is no analytics, account, hosted inference, or default retention.

> Automated Chrome and regression qualification passed. The tester confirmed real Chrome microphone input, audible bilingual output, and Stop/restart after a fix. Native Safari/Firefox, VoiceOver, and broader hardware checks remain unverified; distribution is **NOT READY** pending licensing and packaging review. See the [final qualification](docs/ROADMAP.md#final-qualification).

The 2026-11-22 [qualification report](docs/ROADMAP.md#final-qualification) records automated checks, the tester's physical Chrome results, the corrected Stop regression, and the conditional freeze decision.

## What it demonstrates

- Stateful AudioWorklet resampling and bounded WebSocket transport.
- Revision-aware ASR/translation with final-only speech synthesis.
- Local glossary CRUD, semantic/exact retrieval, and traceable term application.
- Content-free pipeline diagnostics and reproducible licensed-fixture evaluation.
- Explicit permission, error, stop, cleanup, origin, host, size, duration, capacity, and frame-count boundaries.

The app is a measured prototype, not a medical, legal, emergency, or production interpretation service. Small evaluation sets do not establish human-level quality.

## Data path

```mermaid
flowchart LR
  Mic[Browser microphone] --> Worklet[AudioWorklet + resampler]
  Worklet --> WS[Bounded WebSocket on loopback]
  WS --> ASR[faster-whisper ASR]
  ASR --> Marian[Glossary + Marian translation]
  Marian --> Piper[Piper TTS]
  Piper --> Speaker[Browser speaker]
```

The server runs inference locally. The browser requests microphone permission after **Start microphone**. **Stop** ends capture and current playback, then waits for the server to finish the last transcript and translation before closing the session. The versioned protocol and resource boundaries are documented below.

Historical M7 evaluation used 15 pinned English/Spanish recordings: WER p50 0.0769 and CER p50 0.0167. The reported 235.5 ms p50 measured server final-text-to-complete-audio replay with cached assets and warm-up; it is **not** live microphone-to-speaker latency. See [performance evidence](docs/ROADMAP.md#m7-performance) for methods and limitations.

## Run locally

Prerequisites: `uv`, Python 3.12+, Node.js 20+ compatible LTS, npm, and a current AudioWorklet-capable browser. Models require several gigabytes and are downloaded only during explicit preparation/first use.

```bash
# prepare backend and all pinned model artifacts
cd backend
uv sync --locked --dev
uv run verbaflow-prepare-models
uv run uvicorn verbaflow_api.main:app --host 127.0.0.1 --port 8000

# separate terminal
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`, choose a direction, click **Start microphone**, speak, and use **Stop** when finished. Permission is requested only after that click. If denied, allow microphone access for `127.0.0.1` in browser site settings and retry.

For offline use, first prepare models online, then verify all cached artifacts:

```bash
cd backend
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 uv run verbaflow-prepare-models
```

Runtime translation uses separate queue, model-load, and inference bounds. Override them with `VERBAFLOW_TRANSLATION_QUEUE_TIMEOUT_SECONDS`, `VERBAFLOW_TRANSLATION_LOAD_TIMEOUT_SECONDS`, and `VERBAFLOW_TRANSLATION_TIMEOUT_SECONDS`. Model loading is lazy per EN↔ES direction; use the preparation command before an offline demonstration.

An empty offline cache fails with explicit per-model `unavailable` states; it never silently switches to a hosted service.

## Verify

```bash
cd backend
uv lock --check
uv run pytest
uv run ruff check .
uv run ruff format --check .

cd ../frontend
npm ci
npm run test -- --run
npm run lint
npm run typecheck
npm run build
CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" npm run browser:check
```

The backend intentionally has no configured static type checker; none is claimed. Browser automation checks installed Chrome, responsive widths, keyboard order, target size, long text, and permission-denial recovery. It does not replace real microphone, speaker, Safari/Firefox, VoiceOver, or mobile-device testing.

## Architecture and evidence

- [Architecture and trust boundaries](docs/ROADMAP.md#architecture)
- [Versioned WebSocket protocol](docs/ROADMAP.md#protocol)
- [Security and privacy review](docs/ROADMAP.md#security-privacy)
- [Accessibility review](docs/ROADMAP.md#accessibility)
- [Device checklist](docs/ROADMAP.md#device-checklist)
- [Models, datasets, and licenses](docs/ROADMAP.md#licenses)
- [Technical report and interview summary](docs/ROADMAP.md#technical-report)
- [Milestone evidence](docs/ROADMAP.md#milestone-status)
- [Final qualification and freeze decision](docs/ROADMAP.md#final-qualification)

Licensed test speech is fetched into ignored local storage and hash-verified; it is not committed. Pinned models and voices are acquired separately through `verbaflow-prepare-models` and are not part of the source repository. This repository has no project-level license grant. [Distribution licensing](docs/ROADMAP.md#licenses) and packaging remain unresolved, so the qualified scope is private source review and local demonstration, not redistribution of binaries, models, or voices.
