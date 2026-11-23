# M4 local speech output

VerbaFlow uses `piper-tts` 1.8.0 through a small `TtsEngine` boundary. Models load lazily only after an opted-in session produces a final translation. Health checks and sessions without `tts:true` do not download or load voices.

## Fixed voices and licensing

| Language | Voice | Revision | Sample rate | Dataset/license | SHA-256 model |
|---|---|---|---:|---|---|
| English | `en_US-ljspeech-medium` | `375a0fe641dea077c2a47b4e9a056d6da521eed3` | 22,050 Hz | LJ Speech, public domain; trained from scratch | `6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22` |
| Spanish | `es_ES-carlfm-x_low` | same | 16,000 Hz | CarlFM dataset, asserted public domain; trained from scratch | `d69677323a907cd4963f42b29c20a98b5d6bfa7f3e64df339915e4650c00d125` |

Config SHA-256 values are `141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860` (English) and `d9bdfa9ff01eb2bc9e62e7d2593939d1e4c4d8eb7cf75f972731539d12399966` (Spanish). The Piper engine is GPL-3.0-or-later; repository labels do not override per-voice cards or dataset lineage. This repository downloads rather than bundles voice files. Confirm packaging obligations before distribution.

M4–M7 benchmark artifacts retain the former Lessac/DaveFX voice IDs and must not be relabeled. Post-M8 results are a separate baseline. CarlFM is x-low quality, so its clearer lineage comes with an explicit quality trade-off requiring human listening tests.

## Scheduling and safety

- One final translation produces at most one synthesis job. Per-session work is sequential and process-wide concurrency defaults to one.
- Text, audio duration, timeout, chunk size, queue, and replay history are bounded.
- Stop/disconnect cancels scheduling and suppresses stale results. A native inference thread already running cannot be forcibly killed, but cannot send audio after closure.
- Playback uses declared sample rate rather than assuming capture rate. Pause/resume, mute, volume, stop cleanup, replay, and duplicate default playback are explicit.
- Half-duplex gating drops microphone uplink while playback speaks, preventing feedback without claiming interruption/barge-in support.

## Reproducible evaluation

After the one-time model download:

```bash
cd backend
HF_HUB_OFFLINE=1 uv run verbaflow-tts-evaluate --cache-dir .cache/tts
```

The fixed suite has ten short/medium sentences per language, including questions, negation, numbers, names, and longer clauses. It records cold-inclusive p95 and warm-dominated median synthesis latency/real-time factor, sample rate, waveform RMS range, clipped sample count, and process peak RSS. These structural checks do not establish naturalness, pronunciation quality, or human preference.

## Manual browser check

1. Start both services from README and open `http://127.0.0.1:5173` in a current browser.
2. Choose English→Spanish, click **Start microphone**, grant permission, speak one sentence, and pause until a final translation appears.
3. Confirm exactly one audible Spanish result, correct status, working pause/resume, mute/unmute, volume, and replay.
4. Repeat Spanish→English. While output speaks, confirm input frame count stops advancing; after output ends, confirm capture resumes.
5. Stop during playback and during model loading. Confirm audio stops, microphone indicator clears, socket closes, and transcript/translation remain visible after a TTS failure.
6. Deny microphone permission once and confirm no playback or capture starts. Inspect browser console/network for errors and unexpected remote requests.

Record browser/OS, input/output device, both audible outcomes, controls, cleanup, and any console errors. This requires a human with real audio devices; synthetic waveform tests are not a substitute.
