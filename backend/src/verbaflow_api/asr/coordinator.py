import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable

from verbaflow_api.asr.engine import SpeechEngine
from verbaflow_api.asr.segmenter import SegmentEvent, UtteranceSegmenter
from verbaflow_api.asr.stabilizer import TranscriptStabilizer

Send = Callable[[dict[str, object]], Awaitable[None]]
TranscriptCallback = Callable[[dict[str, object]], Awaitable[None]]


class AsrCoordinator:
    """One bounded incremental inference lane for a WebSocket session."""

    def __init__(
        self,
        engine: SpeechEngine,
        segmenter: UtteranceSegmenter,
        send: Send,
        semaphore: asyncio.Semaphore,
        session_id: str,
        language: str,
        on_transcript: TranscriptCallback | None = None,
        stabilization_agreements: int = 2,
        min_partial_interval_ms: int = 0,
    ) -> None:
        self.engine = engine
        self.segmenter = segmenter
        self.send = send
        self.semaphore = semaphore
        self.session_id = session_id
        self.language = language
        self.on_transcript = on_transcript
        self.utterance_id: str | None = None
        self.revision = 0
        self.generation = 0
        self._task: asyncio.Task[None] | None = None
        self.closed = False
        self.skipped_partials = 0
        self.coalesced_partials = 0
        self.stabilizer = TranscriptStabilizer(stabilization_agreements)
        self.min_partial_interval_ms = max(0, min_partial_interval_ms)
        self.last_partial_end_ms = -self.min_partial_interval_ms
        self.last_partial_bytes = 0

    async def initialize(self) -> None:
        await self.send({"type": "asr_loading", "model_state": self.engine.state})
        try:
            load = getattr(self.engine, "load", None)
            if load is not None:
                await asyncio.to_thread(load)
            await self.send({"type": "asr_ready", "model_state": self.engine.state})
        except Exception as exc:
            await self.send(
                {"type": "asr_unavailable", "code": "model_load_failed", "detail": str(exc)[:240]}
            )

    async def push(self, frame: bytes) -> None:
        for event in self.segmenter.push(frame):
            await self._handle(event)

    async def flush(self) -> None:
        event = self.segmenter.flush()
        if event is not None:
            await self._handle(event)
        if self._task is not None:
            await self._task

    async def close(self) -> None:
        self.closed = True
        self.generation += 1
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _handle(self, event: SegmentEvent) -> None:
        if event.kind == "started":
            self.utterance_id = uuid.uuid4().hex
            self.revision = 0
            self.stabilizer.reset()
            self.last_partial_end_ms = -self.min_partial_interval_ms
            self.last_partial_bytes = 0
            await self.send(
                {
                    "type": "speech_segment_started",
                    "session_id": self.session_id,
                    "utterance_id": self.utterance_id,
                    "start_ms": event.start_ms,
                }
            )
        elif event.kind == "partial":
            if len(event.audio) == self.last_partial_bytes:
                self.coalesced_partials += 1
                await self.send(self.metrics("unchanged_partial_coalesced"))
                return
            if event.end_ms - self.last_partial_end_ms < self.min_partial_interval_ms:
                self.coalesced_partials += 1
                await self.send(self.metrics("rate_limited_partial_coalesced"))
                return
            if self._task is not None and not self._task.done():
                self.skipped_partials += 1
                self.coalesced_partials += 1
                await self.send(self.metrics("busy_partial_skipped"))
                return
            self.last_partial_end_ms = event.end_ms
            self.last_partial_bytes = len(event.audio)
            self._schedule(event, final=False)
        elif event.kind == "final":
            previous = self._task if self._task is not None and not self._task.done() else None
            self._schedule(event, final=True, previous=previous)
            await self.send(
                {
                    "type": "speech_segment_ended",
                    "session_id": self.session_id,
                    "utterance_id": self.utterance_id or "",
                    "start_ms": event.start_ms,
                    "end_ms": event.end_ms,
                    "reason": event.reason,
                }
            )

    def _schedule(
        self,
        event: SegmentEvent,
        *,
        final: bool,
        previous: asyncio.Task[None] | None = None,
    ) -> None:
        self.generation += 1
        generation = self.generation
        utterance_id = self.utterance_id or uuid.uuid4().hex
        if final:
            self.utterance_id = utterance_id
        self._task = asyncio.create_task(
            self._infer(event, final, generation, utterance_id, previous)
        )

    async def _infer(
        self,
        event: SegmentEvent,
        final: bool,
        generation: int,
        utterance_id: str,
        previous: asyncio.Task[None] | None,
    ) -> None:
        if previous is not None:
            await asyncio.gather(previous, return_exceptions=True)
        started = time.monotonic_ns()
        initial_state = self.engine.state
        try:
            queued = time.monotonic_ns()
            async with self.semaphore:
                acquired = time.monotonic_ns()
                result = await asyncio.to_thread(self.engine.transcribe, event.audio, self.language)
                completed = time.monotonic_ns()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self.closed:
                await self.send(
                    {"type": "asr_error", "code": "inference_failed", "detail": str(exc)[:240]}
                )
            return
        latency_ms = (time.monotonic_ns() - started) // 1_000_000
        if self.closed or generation != self.generation:
            return
        self.revision += 1
        stabilized = None if final else self.stabilizer.update(result.text)
        transcript: dict[str, object] = {
            "type": "transcript_final" if final else "transcript_partial",
            "session_id": self.session_id,
            "utterance_id": utterance_id,
            "revision": self.revision,
            "text": result.text,
            "language": result.language,
            "start_ms": event.start_ms,
            "end_ms": event.end_ms,
            "is_final": final,
            "inference_latency_ms": latency_ms,
            "stable_text": result.text if final else stabilized.stable,
            "provisional_text": "" if final else stabilized.provisional,
            "stability": "final"
            if final
            else ("display_stable" if stabilized.stable else "provisional"),
        }
        await self.send(transcript)
        await self.send(
            {
                "type": "pipeline_trace",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "stage": "asr_final" if final else "asr_partial",
                "status": "completed",
                "duration_ms": latency_ms,
                "queue_wait_ms": (acquired - queued) // 1_000_000,
                "inference_ms": (completed - acquired) // 1_000_000,
                "input_bytes": len(event.audio),
                "cold": initial_state != "ready",
            }
        )
        if self.on_transcript is not None:
            await self.on_transcript(transcript)
        await self.send(self.metrics("completed"))
        if final:
            self.utterance_id = None
            self.revision = 0

    def metrics(self, state: str) -> dict[str, object]:
        return {
            "type": "asr_metrics",
            "state": state,
            "skipped_partials": self.skipped_partials,
            "coalesced_partials": self.coalesced_partials,
            "inference_busy": self._task is not None and not self._task.done(),
        }
