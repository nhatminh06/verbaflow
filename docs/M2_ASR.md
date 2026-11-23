# M2 Streaming Speech Recognition

## Model and lifecycle

The default is faster-whisper 1.2.1 with multilingual OpenAI Whisper `tiny`, CTranslate2 CPU inference, INT8 compute, and beam size 1. faster-whisper and Whisper use MIT licenses. Model artifacts download from Hugging Face only on first ASR initialization and cache under `VERBAFLOW_ASR_CACHE_DIR`; download is never presented as successful inference. Health checks do not load the model. Tests inject a fake engine.

## Segmentation and incremental semantics

The detector compares normalized frame RMS with a configurable threshold. Defaults are 300 ms minimum activity, 200 ms pre-roll, 600 ms ending silence, 15 seconds maximum, and 1.5-second partial attempts. These are calibrated engineering starting points, not scientifically validated VAD settings. RMS cannot prove human speech.

Only one partial per session runs at once. Busy attempts are skipped and counted. A final invalidates older generations. Process-wide concurrency defaults to one and the shared engine serializes calls. Blocking work never runs on the WebSocket event loop. Stop-time final inference is capped at five seconds.

## Replay fixtures and evaluation

`verbaflow-fetch-fixtures` downloads two pinned, SHA-256-verified human recordings from `podscripter-project/test-fixtures` revision `6e1c1ece...`. They originate in Google FLEURS `en_us` and `es_419` test sets, are CC-BY-4.0, and were re-encoded to 16 kHz mono signed PCM16 without trimming. Attribution: Conneau et al., *FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech* (2022). Audio stays under ignored `.fixtures/`; provenance and hashes are tracked.

`verbaflow-replay` validates WAV format, pads only an incomplete final protocol frame, sends exact 640-byte messages, and prints server events. `verbaflow-evaluate` reports normalized WER/CER, lazy-load-plus-inference wall time, duration, and platform peak RSS. Normalization lowercases, retains alphanumeric characters/spaces, and collapses whitespace.

## Limitations

- Repeated bounded inference is not true streaming Whisper.
- Energy segmentation needs gain/noise calibration and can mistake noise for speech.
- Partial text can be wrong and is never committed text.
- Cancelled thread inference may finish safely; generation checks prevent stale delivery.
- No audio or transcript is persisted or logged by default.
- Physical microphone behavior remains unverified from M1.
