# M7 pipeline evaluation and performance qualification

Date: 2026-11-08. All inference was local on a 10-core Apple M5 MacBook Air with 24 GB RAM, macOS 26.6 arm64, Python 3.12.16, uv 0.13.7, Node 22.23.4, and npm 10.9.9. No GPU-specific backend or paid service was used.

## Causal finding and focused change

The M6 `final→complete audio` span was correctly measured, but it was not a steady-state Piper benchmark. Its 5.14/5.17 second samples included first-ever voice asset download plus model initialization. Translation took 87/124 ms and WebSocket delivery about 7–10 ms; the recorded synthesis span was 5.04/5.03 seconds. With assets cached in a fresh process, direct cold/warm Piper measurements were 876/33 ms (English voice) and 721/39 ms (Spanish voice). Peak RSS was 348 MB.

M7 starts the selected local voice load after the user-authorized session starts, concurrently with capture, using the existing one-slot TTS semaphore. This hides initialization behind the utterance without adding a model, service, queue, or content retention. If speech finishes before loading, synthesis safely waits for that same slot. Close cancels the session task and generation guards prevent late output; a native load already executing in a worker thread cannot be forcibly stopped.

On the same two paced M6 recordings, `final→complete audio` changed from p50 5,152.5 ms / p95 5,168 ms to p50 235.5 ms / p95 305 ms. English was 166 ms and Spanish 305 ms. That is a 95.43% p50 reduction, but it is deliberately **not** presented as an apples-to-apples steady-state speedup: the M6 baseline contained first-time network download, the M7 run used cached assets and session-start warm-up. Final WER/CER remained 0/0 for English and 0.1034/0.0222 for Spanish.

## Instrumentation

The backend emits bounded, content-free `pipeline_trace` events for ASR partial/final, Marian model load, translation, TTS model load, synthesis, and audio delivery. Marian load traces separate cache resolution, tokenizer initialization, model initialization, and queue wait from inference. Records use one server monotonic clock domain and include session/utterance identity, status, duration, relevant byte counts, and cold/warm state. Errors remain typed lifecycle error/timeout events. The frontend retains only the latest trace per known stage and shows an initially collapsed diagnostic list; missing stages say “Not measured this session.” Browser playback timing remains a separate client clock and is not subtracted from server timestamps.

## Broader pipeline evaluation

`uv run verbaflow-fetch-fixtures --suite m7` fetched every suitable short English/Spanish sample in the existing pinned corpus integration: 15 files (8 English, 7 Spanish), including FLEURS, LibriSpeech, MLS, and one two-speaker AMI excerpt. The metadata revision is `c1a8c06925b8a3a32cf87973d59c7301be4a53af`; audio revision is `6e1c1eced6e68bb35b1f1d89c56478229201a2f7`. The ignored manifest stores source, license, reference, duration, and verified SHA-256. This is broader than M6's two files but below the aspirational 20 per language because the pinned source has no more suitable short fixtures.

`uv run verbaflow-pipeline-benchmark --output evaluation/m7_pipeline.json` ran faster-whisper tiny INT8, opposite-direction Marian, and target-language Piper over all 15 files:

| Metric | n | min | p50 | p95/max |
|---|---:|---:|---:|---:|
| WER | 15 | 0 | 0.0769 | 0.5000 |
| CER | 15 | 0 | 0.0167 | 0.2076 |
| ASR ms | 15 | 132.8 | 165.3 | 627.9 |
| translation ms | 15 | 75.5 | 141.2 | 3,359.0 |
| TTS ms | 15 | 71.3 | 150.3 | 1,087.2 |
| TTS RTF | 15 | 0.0169 | 0.0190 | 0.1752 |

With only 15 values, nearest-rank p95 is the maximum and is dominated by cold samples. Total wall time was 12.442 s; process CPU time was 29.240 s (235% of one logical core, reflecting multithreaded native work), and peak process RSS was 2.049 GB. These are process measurements, not system-wide utilization. English mean/median WER was 0.1168/0.0742 (n=8); Spanish 0.1770/0.1500 (n=7).

Five highest-WER cases were inspected rather than hidden:

- Spanish FLEURS fire/rescue sentence: WER 0.50 but CER 0.0897, consistent with several word-level substitutions around a short numeric/time-bearing sentence.
- English FLEURS named-person/court sentence: WER 0.3571, CER 0.1010; names are a known tiny-model weakness.
- Two-speaker AMI meeting excerpt: WER 0.3182, CER 0.2076; overlap, fillers, repetitions, and conversational syntax are unlike clean single-speaker fixtures.
- Spanish FLEURS historical/church sentence: WER 0.2632, CER 0.0877; a longer clause with punctuation and morphology accumulated word errors.
- Spanish MLS literary sentence: WER 0.20, CER 0.0694; archaic/literary vocabulary differs from the conversational pilot domain.

The artifact intentionally omits transcript and translation content; analysis uses the locally hash-pinned reference metadata.

## Quality preservation and reliability

Translation evaluation used a deterministic 25-item WMT13 sample per direction (seed 20261108): EN→ES BLEU 44.04, chrF2 66.82, median 124.3 ms; ES→EN BLEU 39.21, chrF2 64.93, median 108.2 ms. Both completed 25/25 without failure. The 12-item terminology rerun preserved M5 results: exact/hybrid BLEU 60.87, chrF2 74.92, recall 0.80, preferred-term presence 0.875; semantic-only recall remained 0.30. TTS smoke evaluation passed 10 sentences/language with warm p50 RTF 0.0177; its cold-inclusive p95 was 0.4297 EN and 0.3429 ES.

Deterministic tests cover bounded scheduling, stale suppression, malformed frames/controls, timeouts, stop/cleanup, dropped/coalesced partial work, playback interruption, cold/warm traces, serialization, two simultaneous isolated sessions, and ten rapid session cycles with capacity returning to zero. The physical microphone, speaker, audible interruption, responsive-device, and screen-reader checks remain unverified and are not inferred from replay.

## Reproduction and artifacts

Run from `backend/` after `uv sync --locked`: `verbaflow-fetch-fixtures --suite m7`, then `verbaflow-pipeline-benchmark --output evaluation/m7_pipeline.json`. Directional translation, terminology, and paced-streaming artifacts are also under `backend/evaluation/m7_*.json`. The benchmark embeds environment, model configuration/revisions, fixture hashes, and lockfile hashes. Raw fixture audio remains ignored local data.

The frontend lock installs reproducibly with `npm ci`. `npm audit --omit=dev` reports zero findings. Full audit reports 15 development-only findings (2 low, 10 moderate, 1 high, 2 critical) in the pinned Vitest/Vite/ESLint toolchain. The app does not ship those packages, and development servers remain loopback-only; upgrading across the currently required toolchain versions is explicit M8 debt, not silently forced in M7.

## Limits

Fifteen heterogeneous recordings do not support confidence intervals or population claims. No background-noise/accent labels, sustained soak test, GPU comparison, client clock synchronization, or physical-device playback measurement was available. Cold loading remains material if capture is shorter than model load. The improvement should therefore be read as causal latency qualification plus a focused initialization-overlap change, not a claim of universal real-time performance.
