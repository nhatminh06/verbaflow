import threading
from array import array
from pathlib import Path
from typing import Any

from verbaflow_api.asr.engine import Transcript
from verbaflow_api.config import Settings


class FasterWhisperEngine:
    """Thread-safe lazy faster-whisper adapter shared by every session."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._state = "unloaded"
        self._error: str | None = None
        self._load_lock = threading.Lock()
        self._inference_lock = threading.Lock()

    @property
    def state(self) -> str:
        return self._state

    @property
    def error(self) -> str | None:
        return self._error

    def load(self) -> None:
        if self._model is not None:
            return
        with self._load_lock:
            if self._model is not None:
                return
            self._state = "loading"
            try:
                from faster_whisper import WhisperModel

                kwargs: dict[str, object] = {
                    "device": self.settings.asr_device,
                    "compute_type": self.settings.asr_compute_type,
                    "revision": self.settings.asr_revision,
                }
                if self.settings.asr_cache_dir:
                    kwargs["download_root"] = str(Path(self.settings.asr_cache_dir).expanduser())
                self._model = WhisperModel(self.settings.asr_model, **kwargs)
                self._state = "ready"
            except Exception as exc:
                self._state = "error"
                self._error = f"{type(exc).__name__}: {exc}"
                raise

    def transcribe(self, pcm_s16le: bytes, language: str) -> Transcript:
        self.load()
        import numpy as np

        samples = array("h")
        samples.frombytes(pcm_s16le)
        audio = np.asarray(samples, dtype=np.float32) / 32768.0
        with self._inference_lock:
            segments, info = self._model.transcribe(
                audio,
                language=None if language == "auto" else language,
                beam_size=self.settings.asr_beam_size,
                vad_filter=False,
                condition_on_previous_text=False,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
        return Transcript(text=text, language=info.language or language)
