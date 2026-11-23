import asyncio
import json
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError

from verbaflow_api.asr.coordinator import AsrCoordinator
from verbaflow_api.asr.engine import SpeechEngine
from verbaflow_api.asr.segmenter import UtteranceSegmenter
from verbaflow_api.audio.metrics import pcm16_rms
from verbaflow_api.audio.protocol import (
    FRAME_BYTES,
    PingMessage,
    StartMessage,
    StopMessage,
    message_type,
)
from verbaflow_api.audio.session import AudioSession, SessionCapacityError, SessionRegistry
from verbaflow_api.config import Settings
from verbaflow_api.glossary.service import TerminologyTranslationService
from verbaflow_api.glossary.storage import GlossaryStore
from verbaflow_api.translation.coordinator import TranslationCoordinator
from verbaflow_api.translation.engine import TranslationEngine
from verbaflow_api.tts.coordinator import TtsCoordinator
from verbaflow_api.tts.engine import TtsEngine

ERROR_CLOSE = 1008
OVERSIZE_CLOSE = 1009


def build_router(
    settings: Settings,
    registry: SessionRegistry,
    asr_engine: SpeechEngine,
    inference_semaphore: asyncio.Semaphore,
    translation_engine: TranslationEngine,
    translation_semaphore: asyncio.Semaphore,
    tts_engine: TtsEngine,
    tts_semaphore: asyncio.Semaphore,
    glossary_store: GlossaryStore,
    terminology_service: TerminologyTranslationService,
) -> APIRouter:
    router = APIRouter()

    @router.websocket("/api/audio/ws")
    async def audio_socket(websocket: WebSocket) -> None:
        origin = websocket.headers.get("origin")
        if origin not in settings.allowed_origins:
            await websocket.close(code=ERROR_CLOSE, reason="origin_not_allowed")
            return
        await websocket.accept()
        session: AudioSession | None = None
        asr: AsrCoordinator | None = None
        asr_init_task: asyncio.Task[None] | None = None
        translation: TranslationCoordinator | None = None
        tts: TtsCoordinator | None = None
        acquired = False
        send_lock = asyncio.Lock()

        async def send_json(message: dict[str, object]) -> None:
            async with send_lock:
                await websocket.send_json(message)

        async def send_bytes(data: bytes) -> None:
            async with send_lock:
                await websocket.send_bytes(data)

        try:
            while True:
                timeout = (
                    settings.max_session_seconds - session.elapsed_seconds()
                    if session is not None
                    else settings.max_session_seconds
                )
                try:
                    message = await asyncio.wait_for(
                        websocket.receive(), timeout=max(0.001, timeout)
                    )
                except TimeoutError:
                    await send_json({"type": "error", "code": "session_limit"})
                    await websocket.close(code=ERROR_CLOSE, reason="session_limit")
                    break
                if message["type"] == "websocket.disconnect":
                    break
                if session and session.elapsed_seconds() >= settings.max_session_seconds:
                    await send_json({"type": "error", "code": "session_limit"})
                    await websocket.close(code=ERROR_CLOSE, reason="session_limit")
                    break

                data = message.get("bytes")
                text = message.get("text")
                if data is not None:
                    if session is None:
                        await fail(websocket, "audio_before_ready", ERROR_CLOSE)
                        break
                    if len(data) != FRAME_BYTES:
                        code = OVERSIZE_CLOSE if len(data) > FRAME_BYTES else ERROR_CLOSE
                        await fail(websocket, "invalid_frame_size", code)
                        break
                    rms = pcm16_rms(data)
                    level, activity = session.activity.update(rms)
                    session.frames_received += 1
                    if session.frames_received > settings.max_frames_per_session:
                        await fail(websocket, "frame_limit", ERROR_CLOSE)
                        break
                    if asr is not None:
                        await asr.push(data)
                    now = session.clock()
                    if now - session.last_stats_at >= settings.stats_interval_seconds:
                        session.last_stats_at = now
                        await send_json(
                            {
                                "type": "stats",
                                "frames_received": session.frames_received,
                                "rms": round(rms, 6),
                                "level": round(level, 6),
                                "activity": activity,
                                "session_elapsed_ms": int(session.elapsed_seconds() * 1000),
                            }
                        )
                    continue
                if text is None or len(text.encode("utf-8")) > 4096:
                    await fail(websocket, "invalid_control", OVERSIZE_CLOSE)
                    break
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    await fail(websocket, "invalid_json", ERROR_CLOSE)
                    break
                kind = message_type(payload)
                try:
                    if kind == "start":
                        if session is not None:
                            raise ValueError("duplicate_start")
                        start = StartMessage.model_validate(payload)
                        session_id = uuid.uuid4().hex
                        await registry.acquire(session_id)
                        acquired = True
                        session = AudioSession(session_id)
                        await send_json({"type": "ready", "version": 1, "session_id": session_id})
                        if start.tts and not start.translate:
                            await send_json(
                                {"type": "tts_unavailable", "code": "translation_required"}
                            )
                        if start.translate:
                            if not settings.translation_enabled:
                                await send_json(
                                    {
                                        "type": "translation_unavailable",
                                        "code": "translation_disabled",
                                    }
                                )
                            elif start.target_language is None:
                                await send_json(
                                    {
                                        "type": "translation_unavailable",
                                        "code": "target_language_required",
                                    }
                                )
                            else:
                                glossary = None
                                if start.terminology:
                                    if start.glossary_id is None:
                                        await send_json(
                                            {
                                                "type": "terminology_unavailable",
                                                "code": "glossary_required",
                                            }
                                        )
                                    else:
                                        try:
                                            candidate = glossary_store.detail(start.glossary_id)
                                            if candidate.enabled:
                                                glossary = candidate
                                                await send_json(
                                                    {
                                                        "type": "terminology_ready",
                                                        "glossary_id": candidate.glossary_id,
                                                        "glossary_revision": candidate.revision,
                                                        "retrieval_mode": start.retrieval_mode,
                                                    }
                                                )
                                            else:
                                                await send_json(
                                                    {
                                                        "type": "terminology_unavailable",
                                                        "code": "glossary_disabled",
                                                    }
                                                )
                                        except KeyError:
                                            await send_json(
                                                {
                                                    "type": "terminology_unavailable",
                                                    "code": "glossary_not_found",
                                                }
                                            )
                                if start.tts:
                                    if not settings.tts_enabled:
                                        await send_json(
                                            {"type": "tts_unavailable", "code": "tts_disabled"}
                                        )
                                    else:
                                        tts = TtsCoordinator(
                                            tts_engine,
                                            settings,
                                            send_json,
                                            send_bytes,
                                            tts_semaphore,
                                            session_id,
                                        )
                                        tts.warmup(start.target_language)
                                translation = TranslationCoordinator(
                                    translation_engine,
                                    settings,
                                    send_json,
                                    translation_semaphore,
                                    session_id,
                                    start.language,
                                    start.target_language,
                                    tts.on_translation if tts is not None else None,
                                    terminology_service if glossary is not None else None,
                                    glossary,
                                    start.retrieval_mode,
                                    start.provisional_translation,
                                )
                        if start.asr:
                            if not settings.asr_enabled:
                                await send_json({"type": "asr_unavailable", "code": "asr_disabled"})
                            else:
                                asr = AsrCoordinator(
                                    asr_engine,
                                    UtteranceSegmenter(
                                        threshold=settings.speech_threshold,
                                        min_speech_ms=settings.min_speech_ms,
                                        end_silence_ms=settings.end_silence_ms,
                                        pre_roll_ms=settings.pre_roll_ms,
                                        max_utterance_ms=settings.max_utterance_ms,
                                        partial_interval_ms=settings.partial_interval_ms,
                                    ),
                                    send_json,
                                    inference_semaphore,
                                    session_id,
                                    start.language,
                                    translation.on_transcript if translation is not None else None,
                                    settings.asr_stabilization_agreements,
                                    min(
                                        settings.asr_min_partial_interval_ms,
                                        settings.partial_interval_ms,
                                    ),
                                )
                                asr_init_task = asyncio.create_task(asr.initialize())
                    elif kind == "stop":
                        StopMessage.model_validate(payload)
                        if session is None:
                            raise ValueError("stop_before_start")
                        if asr is not None:
                            try:
                                await asyncio.wait_for(
                                    asr.flush(), timeout=settings.asr_stop_timeout_seconds
                                )
                            except TimeoutError:
                                await send_json(
                                    {"type": "asr_error", "code": "final_inference_timeout"}
                                )
                        if translation is not None:
                            try:
                                await asyncio.wait_for(
                                    translation.flush(),
                                    timeout=(
                                        settings.translation_load_timeout_seconds
                                        + settings.translation_queue_timeout_seconds
                                        + settings.translation_timeout_seconds
                                        + 1
                                    ),
                                )
                            except TimeoutError:
                                await send_json(
                                    {"type": "translation_error", "code": "final_inference_timeout"}
                                )
                        if tts is not None:
                            try:
                                await asyncio.wait_for(
                                    tts.flush(), timeout=settings.tts_timeout_seconds + 1
                                )
                            except TimeoutError:
                                await send_json(
                                    {"type": "synthesis_error", "code": "final_synthesis_timeout"}
                                )
                        await send_json(
                            {"type": "stopped", "frames_received": session.frames_received}
                        )
                        await websocket.close(code=status.WS_1000_NORMAL_CLOSURE)
                        break
                    elif kind == "ping":
                        ping = PingMessage.model_validate(payload)
                        await send_json({"type": "pong", "nonce": ping.nonce})
                    else:
                        raise ValueError("unknown_control")
                except SessionCapacityError:
                    await fail(websocket, "capacity_exceeded", 1013)
                    break
                except ValidationError:
                    await fail(websocket, "invalid_control", ERROR_CLOSE)
                    break
                except ValueError as exc:
                    await fail(websocket, str(exc), ERROR_CLOSE)
                    break
        except WebSocketDisconnect:
            pass
        finally:
            if asr_init_task is not None and not asr_init_task.done():
                asr_init_task.cancel()
                await asyncio.gather(asr_init_task, return_exceptions=True)
            if asr is not None:
                await asr.close()
            if translation is not None:
                await translation.close()
            if tts is not None:
                await tts.close()
            if acquired and session is not None:
                await registry.release(session.session_id)

    return router


async def fail(websocket: WebSocket, code: str, close_code: int) -> None:
    await websocket.send_json({"type": "error", "code": code})
    await websocket.close(code=close_code, reason=code)
