# VerbaFlow architecture (M1–M8)

```mermaid
flowchart LR
  U[Explicit user click] --> M[getUserMedia]
  M --> W[AudioWorklet]
  W --> R[Stateful resampler]
  R --> P[320-sample PCM16 frames]
  P --> T[Bounded WebSocket]
  T -->|640-byte binary| S[FastAPI session]
  S --> A[RMS + bounded segmentation]
  A --> I[Shared lazy faster-whisper engine]
  I --> E[Partial and final transcript events]
  E --> C[Final-only translation coordinator]
  C --> X[Lazy EN-ES / ES-EN Marian slots]
  X --> E2[Final translation event]
  E2 --> Y[Lazy fixed Piper voice]
  Y --> B[Typed metadata + binary PCM16 chunks]
  B --> Q[Bounded browser playback queue]
  Q --> D[Paired React source + translation panel]
  Q -. half-duplex gate .-> P
```

The source rate is the actual AudioContext rate. Render quanta are averaged across channels. Linear interpolation preserves fractional phase and a source sample; the assembler preserves incomplete frames. PCM is clamped and encoded little-endian. Only complete buffers cross the worklet port.

The worklet has no network access. Main-thread transport sends only after `ready` and drops newest frames above the high-water mark. The backend retains counters, monotonic timestamps, and amplitude state—not audio. It validates origin, schema, state, size, capacity, and duration.

M2 adds a per-session bounded segmenter and coordinator. Blocking model load/inference runs in worker threads behind a process-wide semaphore and shared engine lock. Only one partial per session may be in flight; overlapping attempts are counted and skipped. Generation IDs suppress stale results. Cleanup cancels session tasks and releases capacity; raw audio and transcript history are not persisted.

M3 adds a process-wide translation engine with independently lazy, fixed-model direction slots and a one-slot inference semaphore. Each slot is single-flight and moves through unloaded/loading/ready/error. Queue acquisition, pinned snapshot resolution plus tokenizer/model initialization, and generation use independent bounded timers. Model calls run locally in worker threads; timed-out native work retains the semaphore until exit, while session generations suppress stale results. Each coordinator keeps final utterance IDs bounded and pairs translations by source utterance ID and revision. Final-only translation is the default; provisional work is bounded and never overwrites a final.

M4 adds the same explicit adapter/coordinator split for TTS. One process-wide semaphore bounds lazy Piper synthesis; per-session tasks preserve final order and emit JSON metadata before every binary chunk. The browser validates sequence and byte length, assembles one utterance, and queues it without assuming a sample rate. Playback authorization begins inside the user gesture. While output speaks, capture callbacks do not upload frames; stop/error/unmount clear pending chunks, queued audio, nodes, context, tracks, and socket. Native synthesis already running after cancellation may finish in its worker thread, but its generation cannot send stale audio.
# M5 terminology path

`GlossaryPanel → REST API → SQLite` owns local glossary lifecycle. At WebSocket start, `audio_ws` snapshots a glossary revision for `TranslationCoordinator`. `TerminologyTranslationService` runs baseline Marian, retrieves exact/semantic candidates, and performs only validated alternative normalization. The immutable final event and evidence feed both the subtitle UI and existing TTS coordinator. Revision-keyed caches prevent stale vectors.

# M6 streaming path

`UtteranceSegmenter` remains the sole audio-boundary owner. `AsrCoordinator` owns one inference task, a per-utterance `TranscriptStabilizer`, revision/generation counters, and coalescing metrics. The stabilizer compares whole normalized tokens across consecutive hypotheses but emits slices of original text. `TranslationCoordinator` optionally consumes only stable partial text, replaces stale target hypotheses by revision, and invokes `TtsCoordinator` only for finals. The frontend reducers independently reject stale transcript/translation revisions; playback continues to gate microphone upload.

# M7 measurement path

Existing ASR, translation, and TTS coordinators measure queue/inference/delivery spans with `monotonic_ns` and emit typed, content-free traces over the existing socket. `TtsCoordinator` begins an optional voice load at authorized session start behind its existing process-wide semaphore; synthesis shares that slot and therefore cannot race model mutation. The offline pipeline runner invokes the same model adapters and records fixture/model/lock provenance, stage distributions, process CPU, and peak RSS. The browser stores only one latest trace per stage and does not mix client playback timestamps with server spans.

# M8 release boundaries

HTTP requests now share the WebSocket's loopback-origin policy and use a trusted-host allow-list. A session has an independent total-frame cap in addition to concurrent-session, duration, message-size, and client-buffer bounds. Runtime model repositories are immutable revisions; Piper model and config files are hash-verified before load. `verbaflow-prepare-models` is the one explicit acquisition/readiness path and reports unavailable components without a hosted fallback.

Release automation remains outside the runtime graph: axe/jsdom checks semantics, installed-Chrome automation checks rendered widths/keyboard/permission recovery, and the two lockfiles reproduce dependencies. Physical sensors, audible playback, OS accessibility APIs, redistribution, and publication remain human gates.

