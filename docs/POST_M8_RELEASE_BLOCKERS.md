# Post-M8 release blocker review

Date: 2026-11-08. No M9 work, publication, deployment, push, or visibility change occurred. The workspace is not a Git repository.

## Outcome

- Automated qualification: **PASS**
- Physical-device/accessibility qualification: **UNVERIFIED**
- Distribution readiness: **NOT READY**
- Publication authorization: **NOT AUTHORIZED**

The Lessac-derived defaults were replaced by voices whose upstream cards explicitly document from-scratch training: `en_US-ljspeech-medium` and `es_ES-carlfm-x_low`. Exact repository revision and ONNX/config hashes are pinned. The TTS protocol is unchanged.

## Validation evidence

| Check | Result |
|---|---|
| `uv sync --dev` | PASS; recreated Python 3.12 environment after workspace rename |
| `uv run pytest` | PASS: 59 tests |
| `uv run ruff check .`; `uv run ruff format --check .` | PASS; PASS |
| `npm ci`; tests; lint; typecheck; build | PASS; 27 tests; PASS; PASS; PASS |
| `npm audit --omit=dev` | PASS: 0 production vulnerabilities |
| focused stop/cancel/session suite | PASS: 24 tests |
| cached offline model preparation | PASS: all six components ready |
| real bilingual TTS suite | PASS: 10 sentences/language; PCM16 mono; EN 22,050 Hz, ES 16,000 Hz |
| real ES→EN replay | PASS: LJSpeech, 465,408 bytes/15 chunks, clean stop |
| real EN→ES cold replay | LIMIT EXPOSED: Marian first load exceeded 20-second timeout; no fake output |
| real EN→ES warm replay | PASS: CarlFM, 147,456 bytes/5 chunks, clean stop |

Separate one-process cached-file TTS measurement: English cold/warm 641.84/37.13 ms; Spanish cold/warm 662.71/26.11 ms. The 10-sentence run reported warm-dominated p50 60.07 ms EN and 33.83 ms ES; cold-inclusive p95 3,342.11 ms and 2,729.09 ms includes artifact acquisition/load and is not a steady-state claim.

Historical M4–M7 artifacts used Lessac/DaveFX and remain unchanged. They are not evidence for replacement-voice performance or quality. Audible naturalness and pronunciation remain unverified.

## Remaining blockers

- Piper 1.8.0 is GPL-3.0-or-later. No distributable bundle/container, complete corresponding-source package, notice set, or legal review was produced.
- CarlFM's public-domain claim and from-scratch card are materially better than DaveFX lineage, but this engineering audit cannot establish every contributor's rights.
- Spanish quality drops from medium to x-low and needs human listening evaluation.
- The Marian cold-start timeout defect was corrected and requalified: queueing, model preparation, and inference now have separate truthful bounds, and cached cold/warm bilingual replays pass. See `POST_M8_COLD_START_QUALIFICATION.md`.
- No physical microphone/speaker, Firefox, or screen-reader session was available. Follow `DEVICE_CHECKLIST.md`.

Ponytail kept the change to existing defaults, allowlist/hashes, one connected test, and evidence documents. Graphify was used before repository navigation to locate voice configuration, Piper, coordinator, replay, and cancellation paths; it is navigation rather than runtime proof. UI/UX Pro Max informed the structured keyboard, VoiceOver, permission recovery, responsive, and failure-evidence checklist before that integration became unavailable in the resumed tool set.
