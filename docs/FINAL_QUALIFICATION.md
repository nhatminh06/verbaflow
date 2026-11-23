# Final qualification and freeze decision

Date: 2026-11-22. This is a qualification of the existing M1–M9 prototype, not authorization to publish it.

## Repository and architecture

This workspace has no `.git` directory. Branch, revision, tracked state, and a reliable pre-edit worktree diff are unavailable. Reviewed `AGENTS.md`, roadmap, architecture/protocol/security/licensing documents, M7/M8/post-M8 evidence, device checklist, manifests, lockfiles, tests, and the browser microphone→worklet→resampler→PCM16→WebSocket→segmenter→ASR→stabilizer→glossary/Marian→Piper→playback path. Source and documentation agree on loopback transport, 640-byte frames, half-duplex playback gating, bounded backend sessions, final-only TTS, per-direction Marian single-flight loading, and cancellation generations. This review and deterministic tests do not prove physical audio behavior.

Two small corrections were made. `sendBounded` previously permitted one frame beyond its 256 KiB high-water cap; it now checks the pending frame too, with a boundary regression test. The idle-session test's 10 ms expiry sometimes occurred before the `ready` assertion; its 500 ms limit retains the expiry check without depending on unusually fast test scheduling. No production session limit changed. Files changed: `frontend/src/hooks/useAudioSession.ts`, its test, `backend/tests/test_api.py`, `AGENTS.md`, `docs/DEVICE_CHECKLIST.md`, and this report.

## Automated evidence

| Command | Exit/result |
|---|---|
| `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv lock --check --offline` | 0; 93 packages resolved |
| `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv sync --locked --offline --dev` | 0; 74 installed packages checked, existing environment only |
| `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline pytest -q` | 0; 63 passed, 0 skipped; one Starlette/httpx deprecation warning |
| `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline ruff check .` | 0 |
| `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline ruff format --check .` | 0; 50 files formatted |
| `npm run test -- --run` | 0; 28 passed in 11 files, 0 skipped |
| `npm run lint`; `npm run typecheck`; `npm run build` | 0 each; Vite 6.0.3 built 41 modules |
| `npm audit --offline --json` | 0; cached advisory data reported zero findings, not a fresh online vulnerability audit |
| `npm run browser:check` | 1; installed headless Chrome aborted at launch before assertions ran |

The initial backend run had 62 passed/1 failed due to the 10 ms idle test. After the timing correction it passed 63/63. `uv` initially could not write its default cache in this sandbox; the temporary cache setting above resolved that environment error. No clean installation, new model download, live replay, physical device test, Safari/Firefox execution, fresh Python vulnerability audit, or fresh online npm advisory query was completed. `graphify query` and `graphify update .` were attempted/required but the Graphify executable and importable package are unavailable; the existing graph artifact was not refreshed. Ponytail and UI/UX Pro Max instructions were reviewed; no visual redesign was made.

## Evaluation and performance boundary

Historical M7 evidence in `M7_PERFORMANCE.md` and machine-readable `backend/evaluation/m7_*.json` covers 15 pinned recordings (8 English, 7 Spanish): WER p50 0.0769, CER p50 0.0167. The 25-item-per-direction WMT13 translation samples reported EN→ES BLEU 44.04 and ES→EN BLEU 39.21. The 12-item terminology sample reported exact/hybrid BLEU 60.87 and recall 0.80; semantic-only recall was 0.30. These were inspected, not rerun here. BLEU is not semantic correctness; retrieval similarity is not accuracy. M7's 235.5 ms p50 is a server `final→complete audio` replay span with cached assets and warm-up, not live microphone-to-speaker latency. Its earlier ~5.1 s comparison included first asset download and is not an equivalent steady-state baseline. Post-M8 cached cold-load and bilingual replay evidence uses replacement voices and must not be merged with older M7 voice timings. Hardware recorded for M7 was Apple M5 MacBook Air, 24 GB RAM, macOS 26.6; current device/hardware measurements were not made.

## Privacy, licensing, and distribution

The source enforces origin, message shape/size, session and frame limits, bounded transport, and local storage boundaries described in `SECURITY_PRIVACY.md`. A scoped filename/pattern scan found no candidate private keys or cloud/API key strings in ordinary repository files; ignored local fixture WAVs were present and were not opened or published. This was a code/test review, not penetration testing or Git-history scanning. No raw audio was uploaded or recorded by this qualification. The existing lockfiles and `LICENSES.md` identify faster-whisper/CTranslate2, pinned Whisper/Marian/MiniLM artifacts, Piper 1.8.0, and hash-verified `en_US-ljspeech-medium` / `es_ES-carlfm-x_low` voices. Model/voice rights are distinct from software licenses. Private local use and a public source repository have different obligations from distributing bundled binaries or weights. Piper GPL corresponding-source/notice planning, transitive license inventory, and qualified voice provenance review remain incomplete. No general distribution clearance is claimed.

## Manual qualification and 60–90 second demonstration

Run the portable launch commands in `DEVICE_CHECKLIST.md` from the repository root, prepare pinned models, then execute and record every row there with browser/OS, device, actual behavior, PASS/FAIL/UNVERIFIED, and evidence. In particular test first grant/denial/revocation/restoration, both spoken directions, audible output, explicit stop during playback, stale-audio suppression, repeated sessions, refresh, backend restart/disconnect, keyboard/VoiceOver, and 375/768/1440 px layouts. Speech-triggered barge-in is not supported; speaking during playback should be gated. Physical microphone, speaker, and interruption remain **UNVERIFIED** until a person completes those steps.

Pending manual demo script: 0–10 s explain loopback/local models and explicit permission; 10–25 s speak “Hello, how are you today?” for Spanish text/audio; 25–40 s switch direction and speak “Hola, cómo estás hoy?” for English text/audio; 40–55 s use an existing glossary term and show the selected match; 55–70 s stop during playback and restart; 70–90 s show `ARCHITECTURE.md` plus the labeled 15-recording M7 result. Record only with consent and show the actual UI and audible behavior. Do not substitute replay output for the physical demo.

## Freeze decision

| Gate | Status |
|---|---|
| M1–M9 feature implementation | PASS by source and existing automated evidence; hardware pending |
| Backend regression | PASS |
| Frontend regression | PASS |
| AI pipeline evaluation | PARTIAL: historical artifacts inspected; no new model rerun or human assessment |
| Physical microphone / speaker | UNVERIFIED / UNVERIFIED |
| Interruption and recovery | UNVERIFIED physically; deterministic tests pass |
| Browser compatibility | UNVERIFIED this run; Chrome automation could not launch |
| Accessibility | PARTIAL: jsdom axe smoke passes; keyboard/screen-reader manual check pending |
| Security and privacy | PARTIAL: static boundaries reviewed; fresh audits incomplete |
| Dependency and model licensing | INCOMPLETE for distribution |
| Reproducibility | PARTIAL: existing offline environment works; clean install unverified |
| Engineering readiness | PARTIAL |
| Portfolio readiness | CONDITIONAL: README/evidence are usable, live demo pending |
| Distribution readiness | NOT READY |
| Project freeze | CONDITIONAL for feature development; complete manual device and licensing gates before a release decision |

No further feature milestone is recommended. Skipped optional redesign, new datasets, broad dependency upgrades, and distribution packaging. Do not publish or distribute from this decision.

## 2026-11-22 automated end-to-end addendum

The earlier browser-launch failure above was a sandbox restriction, not a Chrome defect. With narrowly scoped host execution, the actual FastAPI and Vite services started on `127.0.0.1:8000` and `127.0.0.1:5173`. Both returned HTTP responses and the Vite WebSocket proxy completed real sessions. System: macOS Darwin 25.6.0 arm64, Python 3.12 virtual environment, uv 0.13.7, Node 22.23.4, Chrome 157.0.8103.79. Offline `verbaflow-prepare-models` returned `ready` for ASR, embeddings, both Marian directions, and both Piper voices at the pinned revisions; it emitted one ONNX Runtime telemetry-device-ID persistence warning and used an in-memory ID. No model was downloaded.

The existing `npm run browser:check` passed in installed headless Chrome at 320/390/768/1440/1920 px: no horizontal overflow or target smaller than its 24 px check, keyboard traversal completed, and permission denial left an actionable message and enabled retry. This is browser automation, not native Safari, physical mobile, or VoiceOver. Firefox and Playwright WebKit binaries were not installed; native Safari was not automated.

Chrome's `--use-fake-device-for-media-stream`, `--use-fake-ui-for-media-stream`, and `--use-file-for-fake-audio-capture` flags drove local FLEURS fixtures through the actual `getUserMedia`→AudioWorklet→resampler→WebSocket path. The original 16 kHz PCM WAV samples were repeated threefold into temporary 48 kHz PCM WAVs without changing duration; Chrome loops the file, so English output may contain repeated sentences. This is **real model + synthetic microphone + real browser**, not a physical-device test. The new `npm run browser:synthetic` test observed `ready`, server frame counters, final ASR text, final translation, Piper metadata and nonzero PCM chunks, `AudioBufferSourceNode.start`, Stop during playback, idle recovery, and a second `ready` after restart. English→Spanish: 885 client/884 server frames, transcript began “This scene sensible…”, Spanish output began “Esta escena es sensible…”, playback started, exit 0. Spanish→English: 776 client/767 server frames, transcript began “Contruyimos nuestras casas…”, English output began “We built our houses…”, playback started, exit 0. These machine transcripts contain errors relative to the fixture references; the observations establish pipeline function, not high translation quality or audible intelligibility. Generated PCM was nonempty and contained nonzero samples with typed encoding/channel/sample-rate metadata. No speaker output was heard by a human.

The first English browser run reproduced a UI lifecycle bug: Stop remained at `stopping` for more than 10 seconds even though `AudioContext.close()` resolved. React development `StrictMode` ran effect cleanup on mount, setting `aliveRef` false; the effect did not restore it on remount. `frontend/src/hooks/useAudioSession.ts` now sets that flag in effect setup. A StrictMode hook regression test and both real-browser synthetic tests pass after the correction. `frontend/scripts/synthetic-e2e.mjs` and its package script make the path repeatable. No visual redesign was needed; UI/UX Pro Max's loading-feedback guidance supported verifying a visible idle transition after cancellation.

Existing `verbaflow-replay` also passed with cached models and both fixture WAVs, one final transcript, translation, TTS metadata/chunks, and clean `stopped` per direction. These are **real model + synthetic file + WebSocket**, without the browser capture/playback stages. The runs were warm relative to the already running backend; no new cold/warm latency comparison is claimed. Temporary JSON/logs stayed under `/private/tmp`.

After the fix, exact regression commands returned exit 0: `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline pytest -q` (63 passed, one Starlette/httpx deprecation warning), `uv run --offline ruff check .`, `uv run --offline ruff format --check .` (50 files), `npm run test -- --run` (29 passed, 0 skipped), `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run browser:check`. The prior 28 frontend tests remain historical, not the current count. Backend protocol/error/cancellation conditions have deterministic test coverage; the browser run did not separately induce backend restart, native model failure, missing device, or network loss. `graphify query` remained unavailable, and `graphify update .` could not refresh its graph.

| Current gate | Status |
|---|---|
| Backend / frontend regression | PASS / PASS |
| Real browser E2E / synthetic microphone E2E | PASS in Chrome / PASS |
| Real ASR / translation / TTS | PASS for execution in both directions; quality remains limited by fixtures |
| Browser playback path | PASS for PCM receipt and start; physical audibility UNVERIFIED |
| Interruption and recovery | PARTIAL: Stop during playback and restart pass; other failures rely on unit tests or remain unexecuted |
| Chromium / WebKit / Firefox | PASS / UNVERIFIED / UNVERIFIED |
| Physical microphone / speaker / VoiceOver | UNVERIFIED / UNVERIFIED / UNVERIFIED |
| Portfolio / distribution readiness | CONDITIONAL / NOT READY |
| Project freeze | CONDITIONAL; automated Chrome/AI pipeline is qualified, physical and licensing gates remain |

## Physical-device acceptance attempt — 2026-11-22

Preflight read `AGENTS.md`, this report, `DEVICE_CHECKLIST.md`, and the launch commands. The existing backend and frontend started on loopback ports 8000 and 5173. `GET /api/health` returned HTTP 200 with protocol version 1; the frontend returned HTTP 200. Installed native browsers are Chrome and Safari; Firefox is absent. Direct native Safari inspection through the available computer-use surface was blocked because computer-use permission was not granted. No system permission was changed. Graphify remains unavailable, and this copy is not a Git repository.

The user confirmed in native Chrome that real spoken English→Spanish and Spanish→English each produced text and audible synthesized speech. This is physical microphone and speaker evidence for those two scenarios, supplied by the tester; it is separate from automated Chrome synthetic-microphone evidence. On the first explicit Stop test, audio continued after Stop but restart worked. After the corrective change and a browser refresh, the user confirmed that sound stopped promptly, stayed stopped, and the next session worked. This confirms explicit Stop/restart with the physical audio path; it does not establish speech-triggered barge-in. Native Safari and VoiceOver could not be completed; Firefox is absent. Distribution remains **NOT READY** because licensing and packaging obligations documented above remain unresolved.

Stop-path review found that session cleanup awaited microphone `AudioContext.close()` before stopping browser playback, and `PlaybackManager.stop()` left the old source's `onended` callback attached. Those conditions could delay cancellation and permit a stale callback to change a later playback state. The smallest correction stops and clears playback before awaiting microphone teardown and detaches the old callback before stopping its source. A focused unit assertion verifies callback removal. Real-browser synthetic-microphone tests in both directions force a one-second context-close delay and assert that `AudioBufferSourceNode.stop()` occurs within 750 ms; both passed and restarted. The physical post-fix Stop/restart retest also passed by tester report.

Post-fix full regression: `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline pytest -q` exit 0, 63 passed with one Starlette/httpx deprecation warning; `uv run --offline ruff check .` and `uv run --offline ruff format --check .` exit 0; `npm run test -- --run` exit 0, 29 passed; `npm run lint`, `npm run typecheck`, and `npm run build` exit 0. The browser script passed with exit 0 for English→Spanish and Spanish→English. Files changed during this acceptance attempt: `frontend/src/hooks/useAudioSession.ts`, `frontend/src/audio/playback.ts`, `frontend/src/audio/playback.test.ts`, `frontend/scripts/synthetic-e2e.mjs`, this report, and `docs/DEVICE_CHECKLIST.md`.

Current freeze decision: **ENGINEERING CONDITIONAL** (native Safari/Firefox, VoiceOver, broader hardware conditions and clean-install checks remain), **PORTFOLIO READY for a private, accurately labeled demonstration**, **DISTRIBUTION NOT READY**, **PROJECT FREEZE CONDITIONAL**. No publication is authorized.

Accurate 60–90 second demo sequence, now supported by the two spoken Chrome scenarios and physical Stop retest: 0–10 s introduce local browser capture and loopback inference; 10–25 s speak “Hello, how are you today?” in English→Spanish and let the real translation and speech play; 25–40 s switch to Spanish→English and speak “Hola, cómo estás hoy?”; 40–55 s import or select the existing `backend/evaluation/m5_demo_glossary.json`, enable exact terminology, and say “Inspect the robot arm” to show term evidence (this spoken glossary step remains unverified until performed); 55–70 s press Stop during output and restart; 70–90 s show `docs/ARCHITECTURE.md` and the labeled M7 15-recording evaluation. Rehearse within the timing; do not claim that a video exists or that live end-to-end latency was measured.

## Private source publication audit — 2026-11-22

The tester subsequently authorized Git initialization, an initial commit, and a push to a **private** GitHub repository. This changes the earlier “no publication authorized” statement only for private source preservation; it does not authorize a public repository, release, model/voice upload, deployment, or redistribution. `.gitignore` excludes local model caches, fixture recordings, databases, virtual environments, node modules, build output, generated config files, environment files, logs, Graphify output, and agent tooling. The initial staged set has 132 source, test, lockfile, evaluation, and documentation files; no binary model or recording was staged. A filename/size scan found the largest staged file to be `backend/uv.lock` (about 472 KiB). A scoped staged-content scan found no candidate private keys, common GitHub/OpenAI/AWS token patterns, or local home path after replacing four historical absolute path fields in two evaluation JSON files with repository-relative paths. The evaluation values were preserved. No full dedicated secret scanner or legal review was available.

Final local regression after source documentation and staging changes: `UV_CACHE_DIR=/private/tmp/verbaflow-uv-cache uv run --offline pytest -q` passed 63 tests; `uv run --offline ruff check .` and `uv run --offline ruff format --check .` passed; `npm run test -- --run` passed 29 tests; `npm run lint`, `npm run typecheck`, and `npm run build` passed. The prior Chrome browser and physical-device results above remain the browser/device evidence; documentation and evaluation metadata changes did not alter runtime code. `graphify update .` remains unavailable because the command is not installed. Private portfolio source readiness is **READY**, engineering and project freeze remain **CONDITIONAL**, and distribution remains **NOT READY**. GitHub push and private visibility must be independently verified before calling private publication complete.
