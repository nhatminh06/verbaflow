import asyncio

from verbaflow_api.config import Settings
from verbaflow_api.tts.coordinator import TtsCoordinator
from verbaflow_api.tts.engine import SynthesizedAudio


class FakeTtsEngine:
    def __init__(self, *, delay: float = 0) -> None:
        self.delay = delay
        self.calls: list[tuple[str, str]] = []

    def state(self, language: str) -> str:
        return "ready"

    def voice_id(self, language: str) -> str:
        return f"fake-{language}"

    def synthesize(self, text: str, language: str) -> SynthesizedAudio:
        self.calls.append((text, language))
        if self.delay:
            import time

            time.sleep(self.delay)
        return SynthesizedAudio(b"\x00\x00" * 12, 24_000, 1, 2, f"fake-{language}")


class LoadableFakeTts(FakeTtsEngine):
    ready = False

    def state(self, language: str) -> str:
        return "ready" if self.ready else "unloaded"

    def load(self, language: str) -> None:
        self.ready = True


def translation(utterance_id: str = "u1", text: str = "Hola", language: str = "es"):
    return {
        "type": "translation_final",
        "session_id": "s1",
        "utterance_id": utterance_id,
        "revision": 1,
        "text": text,
        "target_language": language,
    }


async def _synthesizes_final_once_with_framed_binary_audio() -> None:
    events: list[dict[str, object]] = []
    audio: list[bytes] = []
    engine = FakeTtsEngine()

    async def send(event: dict[str, object]) -> None:
        events.append(event)

    async def send_bytes(chunk: bytes) -> None:
        audio.append(chunk)

    coordinator = TtsCoordinator(
        engine,
        Settings(tts_chunk_bytes=10),
        send,
        send_bytes,
        asyncio.Semaphore(1),
        "s1",
    )

    await coordinator.on_translation(translation())
    await coordinator.on_translation(translation())
    await coordinator.flush()

    assert engine.calls == [("Hola", "es")]
    metadata = next(event for event in events if event["type"] == "tts_audio_metadata")
    assert metadata["sample_rate_hz"] == 24_000
    assert metadata["chunk_count"] == 3
    headers = [event for event in events if event["type"] == "tts_audio_chunk"]
    assert [event["sequence"] for event in headers] == [0, 1, 2]
    assert [len(chunk) for chunk in audio] == [10, 10, 4]
    assert b"".join(audio) == b"\x00\x00" * 12
    assert any(event.get("state") == "duplicate_final_skipped" for event in events)
    traces = [event for event in events if event["type"] == "pipeline_trace"]
    assert [event["stage"] for event in traces] == ["audio_delivery", "tts_synthesis"]
    assert all(event["duration_ms"] >= 0 for event in traces)


async def _queues_multiple_finals_without_suppressing_earlier_audio() -> None:
    events: list[dict[str, object]] = []
    audio: list[bytes] = []
    engine = FakeTtsEngine(delay=0.01)

    async def send(event: dict[str, object]) -> None:
        events.append(event)

    async def send_bytes(chunk: bytes) -> None:
        audio.append(chunk)

    coordinator = TtsCoordinator(engine, Settings(), send, send_bytes, asyncio.Semaphore(1), "s1")
    await coordinator.on_translation(translation("u1", "uno"))
    await coordinator.on_translation(translation("u2", "dos"))
    await coordinator.flush()

    assert engine.calls == [("uno", "es"), ("dos", "es")]
    completed = [
        event["utterance_id"] for event in events if event["type"] == "synthesis_completed"
    ]
    assert completed == [
        "u1",
        "u2",
    ]
    assert len(audio) == 2


async def _skips_empty_unsupported_and_oversized_inputs() -> None:
    events: list[dict[str, object]] = []
    engine = FakeTtsEngine()

    async def send(event: dict[str, object]) -> None:
        events.append(event)

    coordinator = TtsCoordinator(
        engine,
        Settings(tts_max_text_chars=4),
        send,
        lambda _data: asyncio.sleep(0),
        asyncio.Semaphore(1),
        "s1",
    )

    await coordinator.on_translation(translation("empty", " "))
    await coordinator.on_translation(translation("lang", "hi", "fr"))
    await coordinator.on_translation(translation("long", "12345"))
    await coordinator.flush()

    assert engine.calls == []
    assert [event["reason"] for event in events if event["type"] == "synthesis_skipped"] == [
        "empty_translation",
        "unsupported_language",
        "input_too_long",
    ]


async def _timeout_and_close_do_not_emit_stale_audio() -> None:
    events: list[dict[str, object]] = []
    audio: list[bytes] = []

    async def send(event: dict[str, object]) -> None:
        events.append(event)

    async def send_bytes(chunk: bytes) -> None:
        audio.append(chunk)

    coordinator = TtsCoordinator(
        FakeTtsEngine(delay=0.04),
        Settings(tts_timeout_seconds=0.005),
        send,
        send_bytes,
        asyncio.Semaphore(1),
        "s1",
    )

    await coordinator.on_translation(translation())
    await coordinator.flush()
    await coordinator.close()
    await asyncio.sleep(0.05)

    assert any(event.get("code") == "synthesis_timeout" for event in events)
    assert audio == []


async def _warmup_is_traced_and_shared_with_synthesis() -> None:
    events: list[dict[str, object]] = []
    engine = LoadableFakeTts()

    async def send(event: dict[str, object]) -> None:
        events.append(event)

    coordinator = TtsCoordinator(
        engine, Settings(), send, lambda _data: asyncio.sleep(0), asyncio.Semaphore(1), "s1"
    )
    coordinator.warmup("es")
    await coordinator.on_translation(translation())
    await coordinator.flush()
    assert engine.ready
    load_trace = next(event for event in events if event.get("stage") == "tts_model_load")
    synthesis_trace = next(event for event in events if event.get("stage") == "tts_synthesis")
    assert load_trace["cold"] is True
    assert synthesis_trace["queue_wait_ms"] >= 0
    assert engine.calls == [("Hola", "es")]


def test_synthesizes_final_once_with_framed_binary_audio() -> None:
    asyncio.run(_synthesizes_final_once_with_framed_binary_audio())


def test_skips_empty_unsupported_and_oversized_inputs() -> None:
    asyncio.run(_skips_empty_unsupported_and_oversized_inputs())


def test_queues_multiple_finals_without_suppressing_earlier_audio() -> None:
    asyncio.run(_queues_multiple_finals_without_suppressing_earlier_audio())


def test_timeout_and_close_do_not_emit_stale_audio() -> None:
    asyncio.run(_timeout_and_close_do_not_emit_stale_audio())


def test_warmup_is_traced_and_shared_with_synthesis() -> None:
    asyncio.run(_warmup_is_traced_and_shared_with_synthesis())
