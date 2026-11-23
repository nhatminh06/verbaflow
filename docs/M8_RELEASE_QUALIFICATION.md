# M8 release qualification

## Decision

The workspace is an automated **PASS** local release candidate, manual device/accessibility **UNVERIFIED**, distribution **NOT READY**, and publication **NOT AUTHORIZED**. These labels are intentionally independent: passing code does not grant redistribution rights or prove real hardware behavior.

## Qualification matrix

| Area | Evidence | Result |
|---|---|---|
| Security boundaries | hostile origin/host, malformed/oversized input, session/frame/duration caps, storage failures, and cleanup tests | PASS |
| Privacy | loopback binding, user gesture, no analytics/retention/content logging, content-free diagnostics | PASS by inspection/tests |
| Backend | locked sync, 58 tests, Ruff lint/format | PASS |
| Frontend | clean install, 27 tests, ESLint, TypeScript, build | PASS |
| Browser automation | installed Chrome, five widths, keyboard order, targets, overflow, long text, mic denial/retry | PASS |
| Real models | cached offline preparation and EN↔ES WebSocket replay through ASR→MT→TTS | PASS |
| Missing models | isolated empty offline caches report every model unavailable and exit nonzero | PASS |
| Physical audio/accessibility | microphone/speaker and screen reader unavailable | UNVERIFIED |
| Supply chain | production npm audit clean; development findings documented; immutable model revisions/hashes | PARTIAL risk accepted for local RC |
| License/distribution | model/dataset inventory complete; voice redistribution unresolved | NOT READY |

## Failure injection coverage

Automated tests cover malformed JSON/control fields, invalid PCM size/state, frame and concurrent-session caps, disconnect/cancellation, slow/busy inference, stale revisions, TTS failure, playback stop, invalid glossary imports, and storage failure. Browser automation forces `NotAllowedError` and verifies actionable recovery. Empty-cache offline startup is a deliberate real failure, not a mock.

Not exercised manually: permission changes while active, physical device removal, sleep/wake, browser refresh during capture, acoustic echo, audible queue interruption, multiple real browser tabs, or operating-system screen-reader interaction.

## Demo script

1. Start the two loopback processes using the README.
2. Show the local-only notice and direction controls.
3. Click **Start microphone**, grant permission, speak one short English turn, and show source, Spanish translation, diagnostics, and audible output.
4. Reverse direction and repeat in Spanish.
5. Stop output, create/select a small glossary, repeat a matching term, and inspect terminology evidence.
6. Demonstrate failure by denying microphone permission and show the actionable retry state.
7. Close/refresh and confirm the browser recording indicator ends.

This script still requires a human with real devices before any recorded demo is claimed.

## Reproduce

Use the exact commands in `MILESTONE_STATUS.md`. Replay artifacts for this run were written only to `/private/tmp`; they contain transcript/translation content and were intentionally not committed. Persistent benchmark claims remain traceable to the versioned M7 report and local licensed fixtures.

Post-M8 voice-lineage remediation and its separate measurements are recorded in `POST_M8_RELEASE_BLOCKERS.md`. M6/M7 artifacts continue to identify their original Lessac/DaveFX voices and were not relabeled.
