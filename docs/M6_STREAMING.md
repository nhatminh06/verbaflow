# M6 advanced streaming intelligence

## Semantics and flow

```mermaid
stateDiagram-v2
  [*] --> Listening
  Listening --> SpeechActive: amplitude segment starts
  SpeechActive --> Transcribing: bounded partial cadence
  Transcribing --> SpeechActive: replace provisional display
  SpeechActive --> Finalizing: silence / stop / max duration
  Finalizing --> Translating: immutable final transcript
  Translating --> Synthesizing: committed translation only
  Synthesizing --> Playing: framed PCM ready
  Playing --> Listening: playback ends; microphone gate opens
  state Error
  Listening --> Error: device/socket failure
  Error --> [*]: cleanup
```

`PROVISIONAL` may change. `DISPLAY-STABLE` is a word-level prefix shared by the configured number of consecutive hypotheses (two by default), but remains part of an active utterance and may shrink. `FINAL` is committed only by the existing silence/stop/max-duration boundary. Punctuation is tokenized separately, Unicode is NFC-normalized for comparison, contractions remain word tokens, and original model text is preserved for display.

The ASR lane remains one task per session behind the shared model semaphore. Unchanged, too-frequent, or busy partial work is coalesced and counted; final work waits for prior inference rather than overlapping it. Audio remains capped by the 15-second utterance limit. No new queue or model was added.

Early translation is opt-in and off by default. It translates only a nonempty display-stable source prefix. Each whole target hypothesis is replaceable and revisioned; no target-prefix append assumption is made. Final translation remains authoritative. Only final translations invoke TTS, and each session retains one glossary snapshot.

## Replay and latency definitions

`verbaflow-replay --mode fast` submits frames as quickly as the socket accepts them. `--mode paced` waits 20 ms per frame and supports deterministic `--jitter-ms`. Saved events carry client monotonic receive offsets. These offsets are not network one-way latency.

- time to first hypothesis: segment-start event received → first nonempty partial received
- time to first stable: segment-start → first partial with a stable prefix
- speech end to final: segment-ended → final transcript
- final to translation: final transcript → final translation
- final to audio: final transcript → complete synthesized payload availability

Reproduce after starting the loopback server:

```bash
uv run verbaflow-replay .fixtures/english.wav --mode paced --language en --target-language es --provisional-translation --output evaluation/m6_english_paced.json
uv run verbaflow-replay .fixtures/spanish.wav --mode paced --language es --target-language en --provisional-translation --output evaluation/m6_spanish_paced.json
uv run verbaflow-streaming-evaluate evaluation/m6_english_paced.json evaluation/m6_spanish_paced.json --output evaluation/m6_summary.json
```

## Real-model evidence

Two revision-pinned CC-BY-4.0 FLEURS files were replayed at original cadence through faster-whisper tiny INT8, Marian, and Piper. MiniLM was not invoked because these general-language fixtures had no labeled glossary terms. Both TTS payloads were ordered and paired to the final translation revision; no provisional revision was synthesized.

| Fixture | WER | CER | partials / stable updates | first hypothesis | first stable | end→final | final→translation | final→audio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| English, 5.64 s | 0.0000 | 0.0000 | 3 / 2 | 1,184 ms | 2,802 ms | 197 ms | 87 ms | 5,137 ms |
| Spanish, 13.44 s | 0.1034 | 0.0222 | 9 / 7 | 2,027 ms | 4,564 ms | 209 ms | 124 ms | 5,168 ms |

For `n=2`, first-hypothesis p50/p95 was 1,605.5/2,027 ms; first-stable 3,683/4,564 ms; end-to-final 203/209 ms; final-to-translation 105.5/124 ms; final-to-audio 5,152.5/5,168 ms. The tiny sample is regression evidence, not statistical proof. Piper RTF was 1.190 English and 0.596 Spanish because each voice cold-loaded during its one sample.

Baseline A exposes the raw first partial and uses final-only translation. Experiment B adds stabilization and therefore delays the stable label by one hypothesis while leaving final WER/CER unchanged. Experiment C added bounded coalescing, but no coalescing occurred under paced replay, so it showed no measured advantage and the fixed 1.5-second inference cadence remains. Experiment D produced replaceable early translations; slow cold Marian caused one English partial to be skipped and demonstrated why this feature stays off by default.

## Bounds, cleanup, and limitations

- Browser uplink remains bounded by 256 KiB and is gated during playback.
- ASR, translation, and TTS each have one per-session task and shared concurrency 1; provisional work is skipped/coalesced instead of queued.
- Histories retain 50 transcript/playback items and 64 backend final IDs; sessions, controls, frames, utterances, model input, synthesis duration, and timeouts remain bounded.
- Stop/disconnect cancels coordinators, releases tracks/AudioContext/socket resources, and generation checks discard stale results. Native inference threads cannot be forcibly stopped; their results are ignored after close.
- The state diagram formalizes existing distributed ownership rather than introducing a second client-authoritative backend state machine.
- Physical microphone, speaker, manual interruption, responsive-device, and screen-reader checks remain unverified on this device-less host.
