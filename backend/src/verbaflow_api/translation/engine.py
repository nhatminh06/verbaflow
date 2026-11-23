from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Translation:
    text: str
    model_id: str
    input_truncated: bool = False
    terminology: tuple[dict[str, object], ...] = ()
    glossary_id: str | None = None
    glossary_revision: int | None = None
    terminology_applied: bool = False
    terminology_fallback: bool = False
    retrieval_latency_ms: int = 0


@dataclass(frozen=True, slots=True)
class ModelLoadMetrics:
    cache_lookup_ms: int
    tokenizer_load_ms: int
    model_load_ms: int
    total_ms: int


class TranslationEngine(Protocol):
    def state(self, source: str, target: str) -> str: ...

    def load(self, source: str, target: str) -> ModelLoadMetrics: ...

    def translate(self, text: str, source: str, target: str) -> Translation: ...


def resolve_direction(source: str, target: str) -> tuple[str, str] | None:
    if source not in {"en", "es"} or target not in {"en", "es"} or source == target:
        return None
    return source, target
