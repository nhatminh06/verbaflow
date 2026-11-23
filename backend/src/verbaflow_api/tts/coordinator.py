import asyncio
import contextlib
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable

from verbaflow_api.asr.coordinator import Send
from verbaflow_api.config import Settings
from verbaflow_api.tts.engine import SynthesizedAudio, TtsEngine


class TtsCoordinator:
    """One final-only synthesis lane for a WebSocket session."""

    def __init__(
        self,
        engine: TtsEngine,
        settings: Settings,
        send: Send,
        send_bytes: Callable[[bytes], Awaitable[None]],
        semaphore: asyncio.Semaphore,
        session_id: str,
    ) -> None:
        self.engine = engine
        self.settings = settings
        self.send = send
        self.send_bytes = send_bytes
        self.semaphore = semaphore
        self.session_id = session_id
        self.closed = False
        self.generation = 0
        self._task: asyncio.Task[None] | None = None
        self._final_ids: set[str] = set()
        self._final_order: deque[str] = deque()
        self._warmup_task: asyncio.Task[None] | None = None

    def warmup(self, language: str) -> None:
        load = getattr(self.engine, "load", None)
        if load is not None and self.engine.state(language) != "ready":
            self._warmup_task = asyncio.create_task(self._warmup(language, load))

    async def _warmup(self, language: str, load: Callable[[str], None]) -> None:
        started = time.monotonic_ns()
        try:
            async with self.semaphore:
                await asyncio.to_thread(load, language)
            await self.send(
                {
                    "type": "pipeline_trace",
                    "session_id": self.session_id,
                    "stage": "tts_model_load",
                    "status": "completed",
                    "duration_ms": (time.monotonic_ns() - started) // 1_000_000,
                    "cold": True,
                }
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self._error("", "model_load_failed", str(exc)[:240])

    async def on_translation(self, event: dict[str, object]) -> None:
        if event.get("type") != "translation_final":
            return
        utterance_id = str(event.get("utterance_id", ""))
        if utterance_id in self._final_ids:
            await self.send(self.metrics("duplicate_final_skipped"))
            return
        self._remember(utterance_id)
        previous = self._task if self._task is not None and not self._task.done() else None
        self._task = asyncio.create_task(self._synthesize(event, self.generation, previous))

    async def flush(self) -> None:
        if self._task is not None:
            await self._task

    async def close(self) -> None:
        self.closed = True
        self.generation += 1
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        if self._warmup_task is not None and not self._warmup_task.done():
            self._warmup_task.cancel()
            await asyncio.gather(self._warmup_task, return_exceptions=True)

    async def _synthesize(
        self,
        event: dict[str, object],
        generation: int,
        previous: asyncio.Task[None] | None,
    ) -> None:
        if previous is not None:
            await asyncio.gather(previous, return_exceptions=True)
        text = str(event.get("text", "")).strip()
        language = str(event.get("target_language", ""))
        utterance_id = str(event.get("utterance_id", ""))
        revision = int(event.get("revision", 0))
        if not text:
            await self._skip(utterance_id, revision, "empty_translation")
            return
        if language not in {"en", "es"}:
            await self._skip(utterance_id, revision, "unsupported_language")
            return
        if len(text) > self.settings.tts_max_text_chars:
            await self._skip(utterance_id, revision, "input_too_long")
            return

        state = self.engine.state(language)
        if state != "ready":
            await self.send(
                {"type": "tts_model_loading", "language": language, "model_state": state}
            )
        await self.send(
            {
                "type": "synthesis_started",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "translation_revision": revision,
                "voice_id": self.engine.voice_id(language),
                "target_language": language,
            }
        )
        started = time.monotonic_ns()
        work = asyncio.create_task(self._run_engine(text, language))
        try:
            audio, queue_wait_ms, inference_ms = await asyncio.wait_for(
                asyncio.shield(work), timeout=self.settings.tts_timeout_seconds
            )
        except TimeoutError:
            work.add_done_callback(self._consume_background_result)
            await self._error(utterance_id, "synthesis_timeout")
            return
        except asyncio.CancelledError:
            work.add_done_callback(self._consume_background_result)
            raise
        except Exception as exc:
            await self._error(utterance_id, "synthesis_failed", str(exc)[:240])
            return
        latency_ms = (time.monotonic_ns() - started) // 1_000_000
        if self.closed or generation != self.generation:
            return
        if audio.duration_seconds > self.settings.tts_max_audio_seconds:
            await self._error(utterance_id, "audio_too_long")
            return
        chunks = math.ceil(len(audio.pcm_s16le) / self.settings.tts_chunk_bytes)
        await self.send(
            {
                "type": "tts_ready",
                "language": language,
                "model_state": self.engine.state(language),
                "voice_id": audio.voice_id,
            }
        )
        await self.send(
            {
                "type": "tts_audio_metadata",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "translation_revision": revision,
                "voice_id": audio.voice_id,
                "target_language": language,
                "encoding": "pcm_s16le",
                "sample_rate_hz": audio.sample_rate,
                "channels": audio.channels,
                "sample_width_bytes": audio.sample_width,
                "sample_count": len(audio.pcm_s16le) // audio.sample_width,
                "duration_ms": round(audio.duration_seconds * 1000),
                "chunk_count": chunks,
                "synthesis_latency_ms": latency_ms,
            }
        )
        offsets = range(0, len(audio.pcm_s16le), self.settings.tts_chunk_bytes)
        delivery_started = time.monotonic_ns()
        first_chunk_ms: int | None = None
        for sequence, offset in enumerate(offsets):
            if self.closed or generation != self.generation:
                return
            chunk = audio.pcm_s16le[offset : offset + self.settings.tts_chunk_bytes]
            await self.send(
                {
                    "type": "tts_audio_chunk",
                    "session_id": self.session_id,
                    "utterance_id": utterance_id,
                    "sequence": sequence,
                    "byte_length": len(chunk),
                    "final": sequence == chunks - 1,
                }
            )
            await self.send_bytes(chunk)
            if first_chunk_ms is None:
                first_chunk_ms = (time.monotonic_ns() - delivery_started) // 1_000_000
        await self.send(
            {
                "type": "synthesis_completed",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "translation_revision": revision,
                "synthesis_latency_ms": latency_ms,
                "audio_duration_ms": round(audio.duration_seconds * 1000),
                "audio_bytes": len(audio.pcm_s16le),
            }
        )
        await self.send(
            {
                "type": "pipeline_trace",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "stage": "audio_delivery",
                "status": "completed",
                "duration_ms": (time.monotonic_ns() - delivery_started) // 1_000_000,
                "first_output_ms": first_chunk_ms or 0,
                "output_bytes": len(audio.pcm_s16le),
                "output_chunks": chunks,
                "cold": False,
            }
        )
        await self.send(
            {
                "type": "pipeline_trace",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "stage": "tts_synthesis",
                "status": "completed",
                "duration_ms": latency_ms,
                "queue_wait_ms": queue_wait_ms,
                "inference_ms": inference_ms,
                "output_bytes": len(audio.pcm_s16le),
                "cold": state != "ready",
            }
        )
        await self.send(self.metrics("completed"))

    async def _run_engine(self, text: str, language: str) -> tuple[SynthesizedAudio, int, int]:
        queued = time.monotonic_ns()
        async with self.semaphore:
            acquired = time.monotonic_ns()
            audio = await asyncio.to_thread(self.engine.synthesize, text, language)
            completed = time.monotonic_ns()
            return (
                audio,
                (acquired - queued) // 1_000_000,
                (completed - acquired) // 1_000_000,
            )

    @staticmethod
    def _consume_background_result(task: asyncio.Task[object]) -> None:
        with contextlib.suppress(Exception, asyncio.CancelledError):
            task.result()

    async def _skip(self, utterance_id: str, revision: int, reason: str) -> None:
        if not self.closed:
            await self.send(
                {
                    "type": "synthesis_skipped",
                    "utterance_id": utterance_id,
                    "translation_revision": revision,
                    "reason": reason,
                }
            )

    async def _error(self, utterance_id: str, code: str, detail: str | None = None) -> None:
        if not self.closed:
            message: dict[str, object] = {
                "type": "synthesis_error",
                "utterance_id": utterance_id,
                "code": code,
            }
            if detail:
                message["detail"] = detail
            await self.send(message)

    def _remember(self, utterance_id: str) -> None:
        self._final_ids.add(utterance_id)
        self._final_order.append(utterance_id)
        while len(self._final_order) > 64:
            self._final_ids.discard(self._final_order.popleft())

    def metrics(self, state: str) -> dict[str, object]:
        return {
            "type": "tts_metrics",
            "state": state,
            "inference_busy": self._task is not None and not self._task.done(),
        }
