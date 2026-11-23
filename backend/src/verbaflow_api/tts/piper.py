import hashlib
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from huggingface_hub import hf_hub_download

from verbaflow_api.config import Settings
from verbaflow_api.tts.engine import SynthesizedAudio

VOICE_PATHS = {
    "en_US-ljspeech-medium": "en/en_US/ljspeech/medium/en_US-ljspeech-medium",
    "es_ES-carlfm-x_low": "es/es_ES/carlfm/x_low/es_ES-carlfm-x_low",
}
VOICE_SHA256 = {
    "en_US-ljspeech-medium": (
        "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
        "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
    ),
    "es_ES-carlfm-x_low": (
        "d69677323a907cd4963f42b29c20a98b5d6bfa7f3e64df339915e4650c00d125",
        "d9bdfa9ff01eb2bc9e62e7d2593939d1e4c4d8eb7cf75f972731539d12399966",
    ),
}


def verify_sha256(path: str, expected: str) -> None:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise RuntimeError("voice_integrity_error")


@dataclass(slots=True)
class _VoiceSlot:
    state: str = "unloaded"
    voice: Any | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


class PiperTtsEngine:
    """Two lazy, fixed Piper voices shared across sessions."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._slots = {"en": _VoiceSlot(), "es": _VoiceSlot()}

    def voice_id(self, language: str) -> str:
        if language == "en":
            return self.settings.tts_en_voice
        if language == "es":
            return self.settings.tts_es_voice
        raise ValueError("unsupported_voice_language")

    def state(self, language: str) -> str:
        return self._slots[language].state if language in self._slots else "unsupported"

    def load(self, language: str) -> None:
        self._load(language)

    def _load(self, language: str) -> _VoiceSlot:
        slot = self._slots.get(language)
        if slot is None:
            raise ValueError("unsupported_voice_language")
        if slot.voice is not None:
            return slot
        with slot.lock:
            if slot.voice is not None:
                return slot
            slot.state = "loading"
            try:
                from piper import PiperVoice

                voice_id = self.voice_id(language)
                stem = VOICE_PATHS.get(voice_id)
                if stem is None:
                    raise ValueError("voice_not_allowlisted")
                common = {
                    "repo_id": "rhasspy/piper-voices",
                    "revision": self.settings.tts_voice_revision,
                    "cache_dir": self.settings.tts_cache_dir,
                }
                model = hf_hub_download(filename=f"{stem}.onnx", **common)
                config = hf_hub_download(filename=f"{stem}.onnx.json", **common)
                model_hash, config_hash = VOICE_SHA256[voice_id]
                verify_sha256(model, model_hash)
                verify_sha256(config, config_hash)
                slot.voice = PiperVoice.load(Path(model), config_path=Path(config))
                slot.state = "ready"
            except Exception:
                slot.state = "error"
                raise
        return slot

    def synthesize(self, text: str, language: str) -> SynthesizedAudio:
        cleaned = " ".join(text.split())
        if not cleaned:
            raise ValueError("empty_input")
        if len(cleaned) > self.settings.tts_max_text_chars:
            raise ValueError("input_too_long")
        slot = self._load(language)
        with slot.lock:
            chunks = list(slot.voice.synthesize(cleaned))
        if not chunks:
            raise RuntimeError("empty_audio")
        first = chunks[0]
        if any(
            (chunk.sample_rate, chunk.sample_width, chunk.sample_channels)
            != (first.sample_rate, first.sample_width, first.sample_channels)
            for chunk in chunks
        ):
            raise RuntimeError("inconsistent_audio_format")
        audio = SynthesizedAudio(
            b"".join(chunk.audio_int16_bytes for chunk in chunks),
            first.sample_rate,
            first.sample_channels,
            first.sample_width,
            self.voice_id(language),
        )
        if audio.sample_width != 2 or audio.channels != 1:
            raise RuntimeError("unsupported_audio_format")
        if audio.duration_seconds > self.settings.tts_max_audio_seconds:
            raise ValueError("audio_too_long")
        return audio
