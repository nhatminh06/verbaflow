import asyncio
import contextlib
import time
from collections import deque
from collections.abc import Awaitable, Callable

from verbaflow_api.asr.coordinator import Send
from verbaflow_api.config import Settings
from verbaflow_api.glossary.models import GlossaryDetail
from verbaflow_api.glossary.retrieval import RetrievalMode
from verbaflow_api.glossary.service import TerminologyTranslationService
from verbaflow_api.translation.engine import ModelLoadMetrics, TranslationEngine, resolve_direction

TranslationCallback = Callable[[dict[str, object]], Awaitable[None]]


class TranslationCoordinator:
    """Bounded, revision-aware translation lane for one audio session."""

    def __init__(
        self,
        engine: TranslationEngine,
        settings: Settings,
        send: Send,
        semaphore: asyncio.Semaphore,
        session_id: str,
        source_lock: str,
        target: str,
        on_translation: TranslationCallback | None = None,
        terminology_service: TerminologyTranslationService | None = None,
        glossary: GlossaryDetail | None = None,
        retrieval_mode: RetrievalMode = "hybrid",
        provisional_translation: bool | None = None,
    ) -> None:
        self.engine = engine
        self.settings = settings
        self.send = send
        self.semaphore = semaphore
        self.session_id = session_id
        self.source_lock = source_lock
        self.target = target
        self.on_translation = on_translation
        self.terminology_service = terminology_service
        self.glossary = glossary
        self.retrieval_mode = retrieval_mode
        self.provisional_translation = (
            settings.provisional_translation
            if provisional_translation is None
            else provisional_translation
        )
        self.translation_revision = 0
        self.generation = 0
        self.closed = False
        self.skipped_partials = 0
        self._task: asyncio.Task[None] | None = None
        self._final_ids: set[str] = set()
        self._final_order: deque[str] = deque()

    async def on_transcript(self, event: dict[str, object]) -> None:
        final = event.get("type") == "transcript_final"
        if not final and not self.provisional_translation:
            return
        if not final and not str(event.get("stable_text", "")).strip():
            return
        utterance_id = str(event.get("utterance_id", ""))
        if final and utterance_id in self._final_ids:
            await self.send(self.metrics("duplicate_final_skipped"))
            return
        if final:
            self._remember_final(utterance_id)
        elif self._task is not None and not self._task.done():
            self.skipped_partials += 1
            await self.send(self.metrics("busy_partial_skipped"))
            return

        previous = (
            self._task if final and self._task is not None and not self._task.done() else None
        )
        if not final:
            self.generation += 1
        generation = self.generation
        self._task = asyncio.create_task(self._translate(event, final, generation, previous))

    async def flush(self) -> None:
        if self._task is not None:
            await self._task

    async def close(self) -> None:
        self.closed = True
        self.generation += 1
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _translate(
        self,
        event: dict[str, object],
        final: bool,
        generation: int,
        previous: asyncio.Task[None] | None,
    ) -> None:
        if previous is not None:
            await asyncio.gather(previous, return_exceptions=True)
        text = str(event.get("text" if final else "stable_text", "")).strip()
        source = (
            self.source_lock if self.source_lock in {"en", "es"} else str(event.get("language", ""))
        )
        utterance_id = str(event.get("utterance_id", ""))
        revision = int(event.get("revision", 0))
        if not text:
            await self._skip(utterance_id, revision, source, "empty_transcript")
            return
        if resolve_direction(source, self.target) is None:
            reason = "same_language" if source == self.target else "unsupported_language"
            await self._skip(utterance_id, revision, source, reason)
            return

        initial_state = self.engine.state(source, self.target)
        if initial_state != "ready":
            await self.send(
                {
                    "type": "translation_model_loading",
                    "source_language": source,
                    "target_language": self.target,
                    "model_state": initial_state,
                }
            )
        load_metrics = None
        if initial_state != "ready":
            load_started = time.monotonic_ns()
            load = getattr(self.engine, "load", None)
            if load is None:
                await self._error(utterance_id, "model_load_failed", "engine has no load method")
                return
            try:
                load_metrics, load_queue_ms = await self._run_load(load, source)
            except TimeoutError as exc:
                code = str(exc) or "model_load_timeout"
                await self._trace_load(load_started, "timeout", None)
                await self._error(utterance_id, code)
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                await self._trace_load(load_started, "error", None)
                await self._error(utterance_id, "model_load_failed", str(exc)[:240])
                return
            if self.closed or generation != self.generation:
                return
            await self.send(
                {
                    "type": "translation_model_ready",
                    "source_language": source,
                    "target_language": self.target,
                    "model_state": self.engine.state(source, self.target),
                    "model_id": getattr(self.engine, "model_id", lambda *_: None)(
                        source, self.target
                    ),
                    "load_duration_ms": load_metrics.total_ms,
                    "cache_lookup_ms": load_metrics.cache_lookup_ms,
                    "tokenizer_load_ms": load_metrics.tokenizer_load_ms,
                    "model_load_ms": load_metrics.model_load_ms,
                }
            )
            await self._trace_load(load_started, "completed", load_metrics, load_queue_ms)

        started = time.monotonic_ns()
        try:
            result, queue_wait_ms, inference_ms = await self._run_inference(text, source)
        except TimeoutError as exc:
            if not self.closed:
                await self._error(utterance_id, str(exc) or "inference_timeout")
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self.closed:
                await self._error(utterance_id, "inference_failed", str(exc)[:240])
            return
        latency_ms = (time.monotonic_ns() - started) // 1_000_000
        if self.closed or generation != self.generation:
            return
        self.translation_revision += 1
        event_out: dict[str, object] = {
            "type": "translation_final" if final else "translation_partial",
            "session_id": self.session_id,
            "utterance_id": utterance_id,
            "source_revision": revision,
            "revision": self.translation_revision,
            "translation_revision": self.translation_revision,
            "text": result.text,
            "source_language": source,
            "target_language": self.target,
            "is_final": final,
            "model_id": result.model_id,
            "input_truncated": result.input_truncated,
            "inference_latency_ms": latency_ms,
            "glossary_id": result.glossary_id,
            "glossary_revision": result.glossary_revision,
            "terminology": list(result.terminology),
            "terminology_applied": result.terminology_applied,
            "terminology_fallback": result.terminology_fallback,
            "retrieval_latency_ms": result.retrieval_latency_ms,
        }
        await self.send(event_out)
        await self.send(
            {
                "type": "pipeline_trace",
                "session_id": self.session_id,
                "utterance_id": utterance_id,
                "stage": "translation",
                "status": "completed",
                "duration_ms": latency_ms,
                "queue_wait_ms": queue_wait_ms,
                "inference_ms": inference_ms,
                "retrieval_ms": result.retrieval_latency_ms,
                "cold": initial_state != "ready",
            }
        )
        if final and self.on_translation is not None:
            await self.on_translation(event_out)
        await self.send(self.metrics("completed"))

    async def _run_load(
        self, load: Callable[[str, str], ModelLoadMetrics], source: str
    ) -> tuple[ModelLoadMetrics, int]:
        queued = time.monotonic_ns()
        try:
            await asyncio.wait_for(
                self.semaphore.acquire(), self.settings.translation_queue_timeout_seconds
            )
        except TimeoutError as exc:
            raise TimeoutError("queue_timeout") from exc
        acquired = time.monotonic_ns()
        work = asyncio.create_task(asyncio.to_thread(load, source, self.target))
        try:
            result = await asyncio.wait_for(
                asyncio.shield(work), self.settings.translation_load_timeout_seconds
            )
        except TimeoutError as exc:
            work.add_done_callback(self._release_after_background)
            raise TimeoutError("model_load_timeout") from exc
        except asyncio.CancelledError:
            work.add_done_callback(self._release_after_background)
            raise
        except Exception:
            self.semaphore.release()
            raise
        self.semaphore.release()
        return result, (acquired - queued) // 1_000_000

    async def _run_inference(self, text: str, source: str):
        queued = time.monotonic_ns()
        try:
            await asyncio.wait_for(
                self.semaphore.acquire(), self.settings.translation_queue_timeout_seconds
            )
        except TimeoutError as exc:
            raise TimeoutError("queue_timeout") from exc
        acquired = time.monotonic_ns()
        work = asyncio.create_task(asyncio.to_thread(self._translate_sync, text, source))
        try:
            result = await asyncio.wait_for(
                asyncio.shield(work), self.settings.translation_timeout_seconds
            )
        except TimeoutError as exc:
            work.add_done_callback(self._release_after_background)
            raise TimeoutError("inference_timeout") from exc
        except asyncio.CancelledError:
            work.add_done_callback(self._release_after_background)
            raise
        except Exception:
            self.semaphore.release()
            raise
        self.semaphore.release()
        completed = time.monotonic_ns()
        return (
            result,
            (acquired - queued) // 1_000_000,
            (completed - acquired) // 1_000_000,
        )

    def _translate_sync(self, text: str, source: str):
        if self.terminology_service is not None and self.glossary is not None:
            return self.terminology_service.translate(
                text, source, self.target, self.glossary, self.retrieval_mode
            )
        return self.engine.translate(text, source, self.target)

    def _release_after_background(self, task: asyncio.Task[object]) -> None:
        self.semaphore.release()
        self._consume_background_result(task)

    async def _trace_load(
        self,
        started: int,
        status: str,
        metrics: ModelLoadMetrics | None,
        queue_wait_ms: int = 0,
    ) -> None:
        event: dict[str, object] = {
            "type": "pipeline_trace",
            "session_id": self.session_id,
            "stage": "translation_model_load",
            "status": status,
            "duration_ms": (time.monotonic_ns() - started) // 1_000_000,
            "queue_wait_ms": queue_wait_ms,
            "cold": True,
        }
        if metrics is not None:
            event.update(
                cache_lookup_ms=metrics.cache_lookup_ms,
                tokenizer_load_ms=metrics.tokenizer_load_ms,
                model_load_ms=metrics.model_load_ms,
            )
        await self.send(event)

    async def _error(self, utterance_id: str, code: str, detail: str | None = None) -> None:
        event: dict[str, object] = {
            "type": "translation_error",
            "code": code,
            "utterance_id": utterance_id,
        }
        if detail:
            event["detail"] = detail
        await self.send(event)

    @staticmethod
    def _consume_background_result(task: asyncio.Task[object]) -> None:
        with contextlib.suppress(Exception, asyncio.CancelledError):
            task.result()

    async def _skip(self, utterance_id: str, revision: int, source: str, reason: str) -> None:
        if self.closed:
            return
        await self.send(
            {
                "type": "translation_skipped",
                "utterance_id": utterance_id,
                "source_revision": revision,
                "source_language": source,
                "target_language": self.target,
                "reason": reason,
            }
        )

    def _remember_final(self, utterance_id: str) -> None:
        self._final_ids.add(utterance_id)
        self._final_order.append(utterance_id)
        while len(self._final_order) > 64:
            self._final_ids.discard(self._final_order.popleft())

    def metrics(self, state: str) -> dict[str, object]:
        return {
            "type": "translation_metrics",
            "state": state,
            "skipped_partials": self.skipped_partials,
            "inference_busy": self._task is not None and not self._task.done(),
        }
