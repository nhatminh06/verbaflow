import threading
import time
from dataclasses import dataclass, field
from typing import Any

from verbaflow_api.config import Settings
from verbaflow_api.translation.engine import ModelLoadMetrics, Translation, resolve_direction


@dataclass(slots=True)
class _ModelSlot:
    state: str = "unloaded"
    model: Any | None = None
    tokenizer: Any | None = None
    error: str | None = None
    load_metrics: ModelLoadMetrics | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


class MarianTranslationEngine:
    """Two lazy fixed-ID Marian model slots shared by all sessions."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._slots = {("en", "es"): _ModelSlot(), ("es", "en"): _ModelSlot()}

    def model_id(self, source: str, target: str) -> str:
        if (source, target) == ("en", "es"):
            return self.settings.translation_en_es_model
        if (source, target) == ("es", "en"):
            return self.settings.translation_es_en_model
        raise ValueError("unsupported_language_pair")

    def state(self, source: str, target: str) -> str:
        direction = resolve_direction(source, target)
        return self._slots[direction].state if direction else "unsupported"

    def revision(self, source: str, target: str) -> str:
        if (source, target) == ("en", "es"):
            return self.settings.translation_en_es_revision
        if (source, target) == ("es", "en"):
            return self.settings.translation_es_en_revision
        raise ValueError("unsupported_language_pair")

    def load(self, source: str, target: str) -> ModelLoadMetrics:
        slot = self._load(source, target)
        assert slot.load_metrics is not None
        return slot.load_metrics

    def _load(self, source: str, target: str) -> _ModelSlot:
        direction = resolve_direction(source, target)
        if direction is None:
            raise ValueError("unsupported_language_pair")
        slot = self._slots[direction]
        if slot.model is not None:
            return slot
        with slot.lock:
            if slot.model is not None:
                return slot
            slot.state = "loading"
            slot.error = None
            try:
                from huggingface_hub import snapshot_download
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

                model_id = self.model_id(source, target)
                started = time.monotonic_ns()
                snapshot = snapshot_download(
                    repo_id=model_id,
                    revision=self.revision(source, target),
                    cache_dir=self.settings.translation_cache_dir,
                )
                cache_done = time.monotonic_ns()
                slot.tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
                tokenizer_done = time.monotonic_ns()
                slot.model = AutoModelForSeq2SeqLM.from_pretrained(snapshot, local_files_only=True)
                slot.model.eval()
                model_done = time.monotonic_ns()
                slot.load_metrics = ModelLoadMetrics(
                    cache_lookup_ms=(cache_done - started) // 1_000_000,
                    tokenizer_load_ms=(tokenizer_done - cache_done) // 1_000_000,
                    model_load_ms=(model_done - tokenizer_done) // 1_000_000,
                    total_ms=(model_done - started) // 1_000_000,
                )
                slot.state = "ready"
            except Exception as exc:
                slot.state = "error"
                slot.error = f"{type(exc).__name__}: {exc}"
                raise
        return slot

    def translate(self, text: str, source: str, target: str) -> Translation:
        cleaned = " ".join(text.split())
        if not cleaned:
            raise ValueError("empty_input")
        if len(cleaned) > self.settings.translation_max_input_chars:
            raise ValueError("input_too_long")
        slot = self._load(source, target)
        with slot.lock:
            encoded = slot.tokenizer(
                cleaned,
                return_tensors="pt",
                truncation=True,
                max_length=self.settings.translation_max_input_tokens,
            )
            truncated = (
                int(encoded["input_ids"].shape[-1]) >= self.settings.translation_max_input_tokens
            )
            output = slot.model.generate(
                **encoded,
                max_new_tokens=self.settings.translation_max_output_tokens,
                num_beams=1,
            )
            translated = slot.tokenizer.batch_decode(output, skip_special_tokens=True)[0].strip()
        return Translation(translated, self.model_id(source, target), truncated)
