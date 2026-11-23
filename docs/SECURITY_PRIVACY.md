# Security and privacy

## Threat model and trust boundary

The trusted unit is one local user, one loopback browser origin, and one loopback FastAPI process. Browser input, WebSocket controls/audio, REST payloads, CSV files, glossary content, and downloaded model bytes are untrusted. Multi-user hosting, internet exposure, hostile local administrators, compromised dependencies, and OS-level microphone compromise are outside this prototype's boundary.

## Enforced controls

- Backend and documented frontend bind to `127.0.0.1`; HTTP trusted hosts and browser origins are allow-listed.
- Microphone access is user-triggered and visibly active; the worklet has no network access.
- Strict, versioned controls reject unknown fields; PCM frames must be exactly 640 bytes.
- Controls are 4 KiB max; sessions are capped at two concurrent, 120 seconds, and 12,000 frames. Browser buffered output is capped at 256 KiB.
- Translation/TTS input, synthesized duration/chunks, glossary sizes, and queues are bounded.
- SQL is parameterized. CSV export neutralizes spreadsheet formula prefixes. Import validation returns stable errors without internals.
- Piper model and config bytes are SHA-256 checked; model repositories use immutable revisions.
- Stop, error, disconnect, and unmount paths release tracks, audio nodes/context, socket tasks, and session capacity. Late native-thread results are generation-suppressed.
- Logs/diagnostics contain state, counts, durations, and byte sizes—not raw audio, transcripts, translations, glossary text, user IDs, analytics, or secrets.

## Data lifecycle

Raw audio, transcripts, translations, and TTS buffers are held only as bounded runtime memory. Glossaries are the sole persistent user content and live in the configured local SQLite file. Model/dataset downloads are explicit; inference has no hosted fallback. Deleting the local database/cache is an operator action and is not automated.

## Residual risks

Loopback does not protect against malicious software running as the same OS user. No general HTTP request-rate limiter exists; fixed resource caps reduce but do not eliminate local denial of service. Native inference cannot be forcibly killed after a timeout. Model ecosystems and development tooling retain supply-chain risk. Browser permission/device behavior needs physical testing. This review is not a penetration test.
