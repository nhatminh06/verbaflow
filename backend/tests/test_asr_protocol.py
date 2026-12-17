import time
from array import array

from fastapi.testclient import TestClient

from verbaflow_api.asr.engine import Transcript
from verbaflow_api.config import Settings
from verbaflow_api.main import create_app
from verbaflow_api.translation.engine import Translation
from verbaflow_api.tts.engine import SynthesizedAudio

ORIGIN = {"origin": "http://127.0.0.1:5173"}


class FakeEngine:
    state = "ready"

    def __init__(self, delay: float = 0.0, fail: bool = False) -> None:
        self.delay = delay
        self.fail = fail
        self.calls: list[tuple[int, str]] = []

    def transcribe(self, pcm_s16le: bytes, language: str) -> Transcript:
        self.calls.append((len(pcm_s16le), language))
        time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("synthetic model failure")
        return Transcript(f"revision {len(self.calls)}", "en" if language == "auto" else language)


class FakeTranslator:
    def state(self, source: str, target: str) -> str:
        return "ready"

    def translate(self, text: str, source: str, target: str) -> Translation:
        return Translation(f"{text} translated", "fake/marian")


class FakeTts:
    def state(self, language: str) -> str:
        return "ready"

    def voice_id(self, language: str) -> str:
        return f"fake-{language}"

    def synthesize(self, text: str, language: str) -> SynthesizedAudio:
        assert text.endswith(" translated")
        return SynthesizedAudio(b"\x01\x00" * 320, 16_000, 1, 2, f"fake-{language}")


def audio(amplitude: int) -> bytes:
    return array("h", [amplitude] * 320).tobytes()


def receive_type(ws: object, expected: str) -> dict:
    while True:
        message = ws.receive_json()  # type: ignore[attr-defined]
        if message["type"] == expected:
            return message


def start_message(language: str = "auto") -> dict:
    return {
        "type": "start",
        "version": 1,
        "encoding": "pcm_s16le",
        "sample_rate_hz": 16000,
        "channels": 1,
        "frame_ms": 20,
        "asr": True,
        "language": language,
    }


def test_partial_final_revision_and_language() -> None:
    engine = FakeEngine()
    settings = Settings(
        stats_interval_seconds=99,
        min_speech_ms=40,
        end_silence_ms=40,
        pre_roll_ms=0,
        partial_interval_ms=40,
    )
    client = TestClient(create_app(settings, engine))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(start_message("es"))
        assert ws.receive_json()["type"] == "ready"
        receive_type(ws, "asr_loading")
        receive_type(ws, "asr_ready")
        for _ in range(4):
            ws.send_bytes(audio(12000))
        partial = receive_type(ws, "transcript_partial")
        assert partial["is_final"] is False
        assert partial["revision"] == 1
        for _ in range(2):
            ws.send_bytes(audio(0))
        ended = receive_type(ws, "speech_segment_ended")
        final = receive_type(ws, "transcript_final")
        assert final["utterance_id"] == ended["utterance_id"] == partial["utterance_id"]
        assert final["revision"] > partial["revision"]
        assert final["language"] == "es"
        ws.send_json({"type": "stop"})
        receive_type(ws, "stopped")
    assert all(language == "es" for _, language in engine.calls)


def test_model_failure_is_reported_without_fake_transcript() -> None:
    engine = FakeEngine(fail=True)
    settings = Settings(min_speech_ms=40, end_silence_ms=40, pre_roll_ms=0)
    client = TestClient(create_app(settings, engine))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(start_message())
        receive_type(ws, "ready")
        receive_type(ws, "asr_loading")
        receive_type(ws, "asr_ready")
        ws.send_bytes(audio(12000))
        ws.send_bytes(audio(12000))
        ws.send_bytes(audio(0))
        ws.send_bytes(audio(0))
        assert receive_type(ws, "asr_error")["code"] == "inference_failed"


def test_slow_inference_skips_overlapping_partial_work() -> None:
    engine = FakeEngine(delay=0.05)
    settings = Settings(
        min_speech_ms=40,
        end_silence_ms=200,
        pre_roll_ms=0,
        partial_interval_ms=40,
    )
    client = TestClient(create_app(settings, engine))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(start_message())
        receive_type(ws, "ready")
        receive_type(ws, "asr_loading")
        receive_type(ws, "asr_ready")
        for _ in range(8):
            ws.send_bytes(audio(12000))
        metrics = receive_type(ws, "asr_metrics")
        assert metrics["state"] == "busy_partial_skipped"
        assert metrics["skipped_partials"] >= 1
        assert metrics["coalesced_partials"] >= 1


def test_final_transcript_is_translated_before_session_stops() -> None:
    settings = Settings(
        stats_interval_seconds=99,
        min_speech_ms=40,
        end_silence_ms=40,
        pre_roll_ms=0,
    )
    client = TestClient(create_app(settings, FakeEngine(), FakeTranslator()))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        start = start_message("en")
        start.update({"translate": True, "target_language": "es"})
        ws.send_json(start)
        receive_type(ws, "ready")
        receive_type(ws, "asr_ready")
        ws.send_bytes(audio(12000))
        ws.send_bytes(audio(12000))
        ws.send_bytes(audio(0))
        ws.send_bytes(audio(0))
        final = receive_type(ws, "transcript_final")
        translated = receive_type(ws, "translation_final")
        assert translated["utterance_id"] == final["utterance_id"]
        assert translated["source_revision"] == final["revision"]
        assert translated["source_language"] == "en"
        assert translated["target_language"] == "es"
        ws.send_json({"type": "stop"})
        receive_type(ws, "stopped")


def test_stop_flushes_current_speech_before_translation() -> None:
    settings = Settings(
        stats_interval_seconds=99,
        min_speech_ms=40,
        end_silence_ms=1000,
        pre_roll_ms=0,
    )
    client = TestClient(create_app(settings, FakeEngine(), FakeTranslator()))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        start = start_message("en")
        start.update({"translate": True, "target_language": "es"})
        ws.send_json(start)
        receive_type(ws, "ready")
        receive_type(ws, "asr_ready")
        ws.send_bytes(audio(12000))
        ws.send_bytes(audio(12000))
        ws.send_json({"type": "stop"})
        final = receive_type(ws, "transcript_final")
        translated = receive_type(ws, "translation_final")
        assert translated["utterance_id"] == final["utterance_id"]
        assert receive_type(ws, "stopped")["type"] == "stopped"


def test_full_turn_delivers_typed_tts_metadata_then_binary_audio() -> None:
    settings = Settings(
        stats_interval_seconds=99,
        min_speech_ms=40,
        end_silence_ms=40,
        pre_roll_ms=0,
        tts_chunk_bytes=640,
    )
    client = TestClient(create_app(settings, FakeEngine(), FakeTranslator(), FakeTts()))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        start = start_message("en")
        start.update({"translate": True, "target_language": "es", "tts": True})
        ws.send_json(start)
        ready = receive_type(ws, "ready")
        receive_type(ws, "asr_ready")
        for amplitude in (12000, 12000, 0, 0):
            ws.send_bytes(audio(amplitude))
        final = receive_type(ws, "transcript_final")
        translated = receive_type(ws, "translation_final")
        metadata = receive_type(ws, "tts_audio_metadata")
        header = receive_type(ws, "tts_audio_chunk")
        payload = ws.receive_bytes()
        completed = receive_type(ws, "synthesis_completed")

        assert translated["utterance_id"] == final["utterance_id"]
        assert metadata["session_id"] == ready["session_id"]
        assert metadata["utterance_id"] == final["utterance_id"]
        assert metadata["encoding"] == "pcm_s16le"
        assert metadata["sample_rate_hz"] == 16_000
        assert header == {
            "type": "tts_audio_chunk",
            "session_id": ready["session_id"],
            "utterance_id": final["utterance_id"],
            "sequence": 0,
            "byte_length": 640,
            "final": True,
        }
        assert len(payload) == completed["audio_bytes"] == 640
        ws.send_json({"type": "stop"})
        receive_type(ws, "stopped")
