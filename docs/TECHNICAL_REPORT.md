# VerbaFlow technical report

## Problem and design

VerbaFlow explores how far a privacy-conscious laptop-only pipeline can take near-real-time bilingual conversation without a cloud speech service. The vertical slice separates capture, transport, segmentation, ASR, translation, terminology, synthesis, playback, and evaluation behind typed contracts. That separation lets deterministic tests replace devices/models at each boundary while real licensed speech still qualifies the integrated path.

The central reliability choice is revision-aware commitment: provisional ASR may change, stable display text is still not final, translation defaults to finals, and only final translation may be spoken. Bounded buffers, one-job model semaphores, fixed resource caps, generation guards, and explicit cleanup keep latency pressure from becoming unbounded memory or stale output.

## Evidence and trade-offs

M7's 15-recording benchmark reported WER p50 0.0769 and p95/max 0.50, stage p50 ASR/translation/TTS of 165/141/150 ms, and peak RSS 2.049 GB. This is a small heterogeneous sample, not a population claim. M8 re-ran one licensed fixture per direction through the actual WebSocket and cached models; both completed through PCM speech delivery. Session-start voice warm-up overlaps an observed cold bottleneck but preserves the same model and final-output policy.

Important negative results are preserved: semantic-only terminology retrieval underperformed exact matching on the small held-out set; adaptive partial coalescing did not activate under paced replay; first-use model acquisition can dominate apparent latency; and real device/accessibility behavior remains unverified. The prototype deliberately avoids a vector service, message broker, telemetry backend, hosted model, Docker layer, and multi-user auth because none is needed for the local milestone.

## Portfolio summary

- Built a typed React/FastAPI streaming speech system with stateful resampling, bounded WebSockets, cancellation-safe coordinators, and local ASR/MT/TTS.
- Designed a revision/utterance protocol that prevents provisional text or stale work from masquerading as committed translation or spoken output.
- Implemented reproducible evaluation across ASR, translation, terminology, speech synthesis, latency, CPU/RSS, failure injection, security, and accessibility automation.
- Hardened local trust boundaries with strict origins/hosts/schemas, resource caps, content-free diagnostics, immutable model revisions, and voice hashes.
- Reported unfavorable measurements, unverified hardware gates, development vulnerabilities, and blocking voice-license terms rather than converting them into release claims.

## Interview discussion prompts

1. Why fixed 20 ms PCM frames and a stateful worklet resampler instead of MediaRecorder chunks?
2. Where do backpressure and half-duplex behavior live, and what gets dropped?
3. How do revision and generation IDs prevent contradictory subtitles and stale audio?
4. Why can cancellation suppress but not terminate a native inference thread?
5. Which benchmark numbers share a clock domain, and why is browser receipt not called network latency?
6. What would change for multi-user or internet deployment?
7. Why is the code an automated pass but distribution still not ready?

## Next authorized work

The next work is release remediation, not a new product milestone: replace/relicense voices, resolve development audit debt, complete the physical-device/screen-reader matrix, record a consented demo, and have distribution obligations reviewed. Publication remains an owner decision.
