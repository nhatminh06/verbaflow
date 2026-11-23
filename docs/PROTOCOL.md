# VerbaFlow Audio Protocol v1

The Vite same-origin endpoint is `ws://127.0.0.1:5173/api/audio/ws`; it proxies to the loopback backend.

1. Client sends the M1 start message, optionally adding `"asr":true`, `"language":"auto"|"en"|"es"`, `"translate":true`, `"target_language":"en"|"es"`, and `"tts":true`.
2. Server replies `{"type":"ready","version":1,"session_id":"<opaque>"}`. Audio before ready is invalid.
3. Each binary message is exactly 320 signed PCM16 little-endian mono samples: 640 bytes / 20 ms.
4. Throttled `stats` contain `frames_received`, normalized `rms`, smoothed `level`, amplitude `activity`, and `session_elapsed_ms`.
5. Client sends `{"type":"stop"}`; server returns `stopped` when feasible and closes normally.

Optional `ping`/`pong` with a 1–64 character nonce supports RTT checks. Controls are capped at 4096 UTF-8 bytes and reject unknown fields. Maximums are two active sessions, 120 seconds/session, 12,000 received frames/session, exact 640-byte binary payloads, and 256 KiB client buffered data. Protocol/state errors close with 1008, oversize with 1009, capacity with 1013, and normal stop with 1000.

## M2 ASR events

- `asr_loading`, `asr_ready`, `asr_unavailable`, and `asr_error` expose model state.
- `speech_segment_started` carries stable session/utterance IDs and monotonic `start_ms`.
- `transcript_partial` carries provisional revision, text, language, bounds, and latency.
- `speech_segment_ended` reports `silence`, `max_duration`, or `stop`.
- `transcript_final` uses the same utterance ID and is immutable after commitment.
- `asr_metrics` reports inference-busy state and skipped partial attempts.

Example final: `{"type":"transcript_final","session_id":"...","utterance_id":"...","revision":4,"text":"This seems sensible.","language":"en","start_ms":460,"end_ms":6020,"is_final":true,"inference_latency_ms":160}`.

M2 is bounded incremental inference, not native token streaming.

## M3 translation events

- `translation_model_loading`, `translation_model_ready`, and `translation_unavailable` expose each direction's lazy model state. Ready events may include total load, cache lookup, tokenizer-load, and model-load milliseconds.
- `translation_partial` exists for the configurable provisional policy, which is disabled by default.
- `translation_final` carries the source `utterance_id`, `source_revision`, source/target language, model ID, truncation flag, and local inference latency.
- `translation_skipped` reports empty, same-language, or unsupported-language input without inventing output.
- `translation_error` distinguishes `queue_timeout`, `model_load_timeout`, `model_load_failed`, `inference_timeout`, and `inference_failed`; `translation_metrics` exposes busy state and skipped provisional work.

Final translation is scheduled only from a final transcript by default. A final utterance ID is translated at most once per session. Queueing, model preparation, and inference have independent bounded timers. Stop flushes ASR first and then waits across those bounds. Same-language and languages outside English/Spanish are explicit skips.

Example: `{"type":"translation_final","session_id":"...","utterance_id":"...","source_revision":1,"revision":1,"text":"Esto parece sensato.","source_language":"en","target_language":"es","is_final":true,"model_id":"Helsinki-NLP/opus-mt-en-es","input_truncated":false,"inference_latency_ms":2421}`.

## M4 speech synthesis events

TTS is opt-in per session with `"tts":true` and consumes committed `translation_final` events only. The server emits `synthesis_started`, lifecycle/error events, then `tts_audio_metadata`. Every `tts_audio_chunk` JSON header is immediately followed by one binary PCM payload of the declared byte length. Metadata supplies the voice, language, `pcm_s16le` encoding, actual sample rate, mono channel count, sample width/count, duration, chunk count, and synthesis latency. `synthesis_completed` ends the utterance.

The server accepts only English/Spanish, 1,000 text characters, 30 seconds of synthesized audio, one process-wide synthesis job, and 32,000-byte outbound chunks by default. Each final utterance is synthesized at most once; empty, duplicate, unsupported, timed-out, stopped, and stale work cannot emit translation-like or late audio output. The browser keeps at most eight queued utterances and 50 replayable items. Playback starts only after the user-triggered microphone action authorizes audio, and microphone frames are not uploaded while speech output is active (half duplex).
# M5 terminology extension

The version-1 `start` control may include `terminology` (boolean), `glossary_id` (string), and `retrieval_mode` (`exact`, `semantic`, or `hybrid`). The server snapshots the enabled glossary revision and emits `terminology_ready`; missing/disabled glossaries emit `terminology_unavailable`, then translation safely continues without assistance.

Final translation events add nullable `glossary_id`, `glossary_revision`, `retrieval_latency_ms`, `terminology_applied`, `terminology_fallback`, and bounded evidence. Each item identifies the entry, source/preferred terms, method/score/span, application state, and reason. TTS still consumes committed final translations only.

# M6 streaming extension

`start.provisional_translation` is an optional strict boolean and defaults false. Partial transcript events add `stable_text`, `provisional_text`, and `stability` (`provisional` or `display_stable`); final events use the same fields with the complete text, empty suffix, and `final`. Display stability is not commitment. ASR metrics add cumulative `coalesced_partials`.

Provisional translations use `translation_partial`, carry `source_revision` plus monotonic per-session `translation_revision`, remain wholly replaceable, and never trigger TTS. Final translation retains the utterance identity and is the only authoritative/synthesizable result. Unknown start fields and client-submitted server lifecycle events remain rejected.

# M7 performance extension

`pipeline_trace` is a server-only, content-free diagnostic event. It identifies `session_id`, optional `utterance_id`, stage (`asr_partial`, `asr_final`, `translation_model_load`, `translation`, `tts_model_load`, `tts_synthesis`, or `audio_delivery`), status, monotonic duration, optional queue/inference/cache/tokenizer/model/first-output duration, byte counts, and cold/warm state. It never carries audio, transcript, translation, or glossary content. Durations are comparable only within the server monotonic clock domain; browser receipt/playback uses a separate client clock.

