import asyncio
import threading
import time
from dataclasses import replace

import pytest

from verbaflow_api.config import Settings
from verbaflow_api.translation.coordinator import TranslationCoordinator
from verbaflow_api.translation.engine import ModelLoadMetrics, Translation, resolve_direction


class FakeTranslator:
    def __init__(self, delay: float = 0) -> None:
        self.delay = delay
        self.calls: list[tuple[str, str, str]] = []

    def state(self, source: str, target: str) -> str:
        return "ready"

    def translate(self, text: str, source: str, target: str) -> Translation:
        if self.delay:
            import time

            time.sleep(self.delay)
        self.calls.append((text, source, target))
        return Translation(f"translated: {text}", "fake/model")


class ColdTranslator(FakeTranslator):
    def __init__(self, load_delay: float = 0, fail: bool = False) -> None:
        super().__init__()
        self.load_delay = load_delay
        self.fail = fail
        self.load_calls = 0
        self.model_state = "unloaded"
        self.lock = threading.Lock()

    def state(self, source: str, target: str) -> str:
        return self.model_state

    def load(self, source: str, target: str) -> ModelLoadMetrics:
        with self.lock:
            if self.model_state == "ready":
                return ModelLoadMetrics(0, 0, 0, 0)
            self.load_calls += 1
            self.model_state = "loading"
            time.sleep(self.load_delay)
            if self.fail:
                self.model_state = "error"
                raise RuntimeError("offline cache missing")
            self.model_state = "ready"
            return ModelLoadMetrics(2, 3, 5, 10)

    def model_id(self, source: str, target: str) -> str:
        return "fake/model"


def transcript(**changes: object) -> dict[str, object]:
    event: dict[str, object] = {
        "type": "transcript_final",
        "utterance_id": "u1",
        "revision": 2,
        "text": "hello world",
        "language": "en",
    }
    event.update(changes)
    return event


def collector(messages: list[dict[str, object]]):
    async def send(message: dict[str, object]) -> None:
        messages.append(message)

    return send


def test_direction_is_only_bidirectional_english_spanish() -> None:
    assert resolve_direction("en", "es") == ("en", "es")
    assert resolve_direction("es", "en") == ("es", "en")
    assert resolve_direction("en", "en") is None
    assert resolve_direction("fr", "en") is None


@pytest.mark.anyio
async def test_final_translation_preserves_pairing_and_is_deduplicated() -> None:
    messages: list[dict[str, object]] = []
    engine = FakeTranslator()
    coordinator = TranslationCoordinator(
        engine, Settings(), collector(messages), asyncio.Semaphore(1), "session", "auto", "es"
    )
    event = transcript()
    await coordinator.on_transcript(event)
    await coordinator.flush()
    await coordinator.on_transcript(event)
    await coordinator.flush()

    result = next(item for item in messages if item["type"] == "translation_final")
    assert result["utterance_id"] == "u1"
    assert result["source_revision"] == 2
    assert result["source_language"] == "en"
    assert result["target_language"] == "es"
    assert engine.calls == [("hello world", "en", "es")]
    trace = next(item for item in messages if item["type"] == "pipeline_trace")
    assert trace["stage"] == "translation"
    assert trace["queue_wait_ms"] >= 0
    assert trace["inference_ms"] >= 0


@pytest.mark.anyio
async def test_queued_final_translations_are_not_suppressed() -> None:
    messages: list[dict[str, object]] = []
    coordinator = TranslationCoordinator(
        FakeTranslator(delay=0.01),
        Settings(),
        collector(messages),
        asyncio.Semaphore(1),
        "session",
        "en",
        "es",
    )

    await coordinator.on_transcript(transcript(utterance_id="u1", text="first"))
    await coordinator.on_transcript(transcript(utterance_id="u2", text="second"))
    await coordinator.flush()

    finals = [item for item in messages if item["type"] == "translation_final"]
    assert [(item["utterance_id"], item["text"]) for item in finals] == [
        ("u1", "translated: first"),
        ("u2", "translated: second"),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("event", "source_lock", "target", "reason"),
    [
        (transcript(text=""), "auto", "es", "empty_transcript"),
        (transcript(language="fr"), "auto", "es", "unsupported_language"),
        (transcript(language="es"), "auto", "es", "same_language"),
    ],
)
async def test_invalid_translation_inputs_are_explicitly_skipped(
    event: dict[str, object], source_lock: str, target: str, reason: str
) -> None:
    messages: list[dict[str, object]] = []
    coordinator = TranslationCoordinator(
        FakeTranslator(),
        Settings(),
        collector(messages),
        asyncio.Semaphore(1),
        "s",
        source_lock,
        target,
    )
    await coordinator.on_transcript(event)
    await coordinator.flush()
    assert messages[-1]["type"] == "translation_skipped"
    assert messages[-1]["reason"] == reason


@pytest.mark.anyio
async def test_translation_timeout_is_reported() -> None:
    messages: list[dict[str, object]] = []
    settings = replace(Settings(), translation_timeout_seconds=0.001)
    coordinator = TranslationCoordinator(
        FakeTranslator(delay=0.02),
        settings,
        collector(messages),
        asyncio.Semaphore(1),
        "s",
        "en",
        "es",
    )
    await coordinator.on_transcript(transcript())
    await coordinator.flush()
    assert messages[-1]["type"] == "translation_error"
    assert messages[-1]["code"] == "inference_timeout"


@pytest.mark.anyio
async def test_cold_load_has_distinct_lifecycle_and_phase_metrics() -> None:
    messages: list[dict[str, object]] = []
    engine = ColdTranslator()
    coordinator = TranslationCoordinator(
        engine, Settings(), collector(messages), asyncio.Semaphore(1), "s", "en", "es"
    )
    await coordinator.on_transcript(transcript())
    await coordinator.flush()

    assert engine.load_calls == 1
    assert [item["type"] for item in messages[:2]] == [
        "translation_model_loading",
        "translation_model_ready",
    ]
    load_trace = next(
        item
        for item in messages
        if item.get("type") == "pipeline_trace" and item.get("stage") == "translation_model_load"
    )
    assert load_trace == {
        "type": "pipeline_trace",
        "session_id": "s",
        "stage": "translation_model_load",
        "status": "completed",
        "duration_ms": load_trace["duration_ms"],
        "queue_wait_ms": 0,
        "cold": True,
        "cache_lookup_ms": 2,
        "tokenizer_load_ms": 3,
        "model_load_ms": 5,
    }
    assert any(item["type"] == "translation_final" for item in messages)


@pytest.mark.anyio
async def test_model_load_timeout_never_starts_or_emits_stale_inference() -> None:
    messages: list[dict[str, object]] = []
    engine = ColdTranslator(load_delay=0.03)
    settings = replace(Settings(), translation_load_timeout_seconds=0.001)
    coordinator = TranslationCoordinator(
        engine, settings, collector(messages), asyncio.Semaphore(1), "s", "en", "es"
    )
    await coordinator.on_transcript(transcript())
    await coordinator.flush()
    await asyncio.sleep(0.04)

    assert engine.calls == []
    assert any(
        item.get("type") == "translation_error" and item.get("code") == "model_load_timeout"
        for item in messages
    )
    assert not any(item.get("type") == "translation_final" for item in messages)


@pytest.mark.anyio
async def test_model_load_failure_is_explicit_and_retryable() -> None:
    messages: list[dict[str, object]] = []
    engine = ColdTranslator(fail=True)
    coordinator = TranslationCoordinator(
        engine, Settings(), collector(messages), asyncio.Semaphore(1), "s", "en", "es"
    )
    await coordinator.on_transcript(transcript())
    await coordinator.flush()
    engine.fail = False
    await coordinator.on_transcript(transcript(utterance_id="u2"))
    await coordinator.flush()

    assert engine.load_calls == 2
    assert any(item.get("code") == "model_load_failed" for item in messages)
    assert any(item.get("type") == "translation_final" for item in messages)


@pytest.mark.anyio
async def test_concurrent_sessions_share_one_model_load() -> None:
    messages: list[dict[str, object]] = []
    engine = ColdTranslator(load_delay=0.01)
    semaphore = asyncio.Semaphore(1)
    first = TranslationCoordinator(
        engine, Settings(), collector(messages), semaphore, "s1", "en", "es"
    )
    second = TranslationCoordinator(
        engine, Settings(), collector(messages), semaphore, "s2", "en", "es"
    )

    await asyncio.gather(
        first.on_transcript(transcript(utterance_id="u1")),
        second.on_transcript(transcript(utterance_id="u2")),
    )
    await asyncio.gather(first.flush(), second.flush())

    assert engine.load_calls == 1
    assert len([item for item in messages if item.get("type") == "translation_final"]) == 2


@pytest.mark.anyio
async def test_provisional_translation_is_replaceable_and_never_committed_callback() -> None:
    messages: list[dict[str, object]] = []
    committed: list[dict[str, object]] = []

    async def on_translation(event: dict[str, object]) -> None:
        committed.append(event)

    coordinator = TranslationCoordinator(
        FakeTranslator(),
        Settings(),
        collector(messages),
        asyncio.Semaphore(1),
        "s",
        "en",
        "es",
        on_translation,
        provisional_translation=True,
    )
    await coordinator.on_transcript(
        transcript(type="transcript_partial", revision=1, stable_text="hello", text="hello wor")
    )
    await coordinator.flush()
    assert [item["type"] for item in messages if str(item["type"]).startswith("translation_")][
        0
    ] == "translation_partial"
    assert committed == []

    await coordinator.on_transcript(transcript(revision=2, text="hello world"))
    await coordinator.flush()
    assert len(committed) == 1
    assert committed[0]["type"] == "translation_final"
    assert committed[0]["source_revision"] == 2
