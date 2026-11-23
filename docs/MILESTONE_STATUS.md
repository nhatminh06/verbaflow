# Milestone 8 — Release-candidate status

Date: 2026-11-08  
Repository state: workspace is not a Git repository; no commit/hash is available  
Publication: **NOT AUTHORIZED**

## Four-part assessment

- Automated qualification: **PASS**
- Physical-device and manual accessibility qualification: **UNVERIFIED**
- Distribution readiness: **NOT READY**
- Publication/deployment: **NOT AUTHORIZED**

Automated M1–M8 behavior passes on the local Apple M5/macOS 26.6 environment, including two real-model bilingual WebSocket replays. This is a local release candidate, not a distributable release: the English Lessac voice has research/non-transfer terms and the Spanish voice derives from it, so voice redistribution needs replacement or qualified license review. No physical microphone/speaker was exposed to this session, and no manual screen-reader run was performed.

## Commands and exact results

| Command | Result |
|---|---|
| `uv sync --dev`; `uv lock --check` | PASS; 93 locked packages |
| `uv run pytest` | PASS; 59 tests after post-M8 voice replacement, one upstream Starlette/httpx deprecation warning |
| `uv run ruff check .`; `uv run ruff format --check .` | PASS; 50 files formatted |
| backend static type check | NOT CONFIGURED; attempted `mypy` was absent and is not claimed |
| `npm ci` | PASS; 302 packages installed from lock |
| `npm run test -- --run` | PASS; 11 files, 27 tests, including axe semantic smoke |
| `npm run lint`; `npm run typecheck`; `npm run build` | PASS; PASS; PASS |
| `npm run browser:check` | PASS in installed Chrome 156 at 320/390/768/1440/1920 px; synthetic permission denial/retry passed |
| `npm audit --omit=dev` | PASS; 0 production vulnerabilities |
| full `npm ci` audit | 15 development-only findings: 2 low, 10 moderate, 1 high, 2 critical; unresolved pending non-forced toolchain upgrade |
| offline `verbaflow-prepare-models` with populated caches | PASS; ASR, two MT, embeddings, and two TTS voices ready at pinned revisions |
| same command with empty isolated caches | EXPECTED FAIL; exit 1 and six explicit `unavailable` states, no hosted fallback |
| real WebSocket replay EN→ES | PASS; final ASR/translation, 6 PCM chunks/183,808 bytes, clean stop |
| real WebSocket replay ES→EN | PASS; final ASR/translation, 12 PCM chunks/357,888 bytes, clean stop |
| physical mic, audible output, VoiceOver, mobile Safari | UNVERIFIED; hardware/UI access unavailable |

Runtime versions: backend Python 3.12.16 through uv (system `python3` is unsupported 3.9.6), uv 0.13.7, Node 22.23.4, npm 10.9.9, Chrome 156.0.8078.81.

## Release changes

- Added strict HTTP origin and trusted-host checks plus a 12,000-frame/session cap; existing schema, frame-size, duration, capacity, and cleanup boundaries remain enforced.
- Pinned ASR and Piper repository revisions and verify both Piper model/config SHA-256 hashes.
- Added one explicit preparation command covering every runtime model and a deterministic empty-cache failure check.
- Stabilized glossary import/storage errors without exposing internals; retained parameterized SQL and CSV formula neutralization.
- Added automated axe semantics, exact-width Chrome checks, keyboard/target/overflow checks, responsive corrections, readable contrast, and actionable microphone errors.
- Reworked operator, privacy, accessibility, provenance, license, and portfolio documentation without adding runtime services.

## Known risks and deferrals

- Voice distribution is blocked; see `LICENSES.md`. This is factual inventory, not legal advice.
- Chrome automation used synthetic media denial. Safari, Firefox, mobile hardware, VoiceOver, acoustic feedback, unplug/reconnect, suspend/resume, and audible stop remain manual gates.
- The server is loopback-only and resource bounded but has no general temporal HTTP rate limiter; local same-user denial of service remains possible.
- Native model calls cannot be forcibly terminated; generation guards discard late results, while native work may finish.
- Development audit findings and the upstream test-client deprecation remain maintenance debt.
- No demo video was recorded because physical audio was unavailable; scripted replay is evidence, not a substitute.

## Post-M8 blocker update

Restricted Lessac/DaveFX defaults were replaced by pinned, hash-verified, from-scratch LJSpeech/CarlFM voices. Bilingual real synthesis and warm recorded-audio replay pass; a recreated-environment cold EN→ES Marian load exceeded the existing 20-second timeout and is documented separately. Distribution remains **NOT READY** because GPL packaging/compliance and qualified license review are incomplete, and physical-device/accessibility remains **UNVERIFIED**. See `POST_M8_RELEASE_BLOCKERS.md`.

## Post-M8 cold-start corrective update

The Marian first-use defect is corrected: queue wait, pinned model preparation, and inference now have separate bounded timers and typed failures. Backend 63 tests and frontend 28 tests pass with all configured static/build gates. Real cached/offline cold EN→ES, warm EN→ES, and cold ES→EN WebSocket replays completed through TTS and clean stop; an isolated empty offline cache produced an explicit model error. Overall release status remains **PARTIAL** because physical-device/accessibility and distribution gates are unchanged. See `POST_M8_COLD_START_QUALIFICATION.md`.

## Integrations

Ponytail full mode shaped the smallest complete release changes and connected checks. Graphify queried the existing knowledge graph before source navigation and was refreshed after changes. UI/UX Pro Max guidance informed focus, target-size, status, contrast, long-text, and responsive checks. None is an application dependency.
