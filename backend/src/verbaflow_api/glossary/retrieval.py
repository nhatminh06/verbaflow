import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from verbaflow_api.config import Settings
from verbaflow_api.glossary.models import EntryRecord, GlossaryDetail

RetrievalMode = Literal["exact", "semantic", "hybrid"]


@dataclass(frozen=True, slots=True)
class Match:
    entry: EntryRecord
    method: str
    score: float | None
    span: tuple[int, int] | None
    reason: str

    def metadata(self, applied: bool, reason: str) -> dict[str, object]:
        return {
            "entry_id": self.entry.entry_id,
            "source_term": self.entry.source_term,
            "preferred_translation": self.entry.preferred_translation,
            "method": self.method,
            "similarity": round(self.score, 4) if self.score is not None else None,
            "matched_span": list(self.span) if self.span else None,
            "applied": applied,
            "reason": reason,
        }


class Embeddings(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


class SentenceTransformerEmbeddings:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: object | None = None
        self._lock = threading.Lock()

    def encode(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    self.settings.embedding_model,
                    revision=self.settings.embedding_revision,
                    cache_folder=self.settings.embedding_cache_dir,
                    trust_remote_code=False,
                )
            return np.asarray(
                self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )


class TerminologyRetriever:
    def __init__(self, settings: Settings, embeddings: Embeddings | None = None) -> None:
        self.settings = settings
        self.embeddings = embeddings or SentenceTransformerEmbeddings(settings)
        self._cache: dict[tuple[str, int, str, str], tuple[list[EntryRecord], np.ndarray]] = {}
        self._lock = threading.Lock()

    def retrieve(
        self,
        text: str,
        glossary: GlossaryDetail,
        source: str,
        target: str,
        mode: RetrievalMode,
    ) -> tuple[list[Match], int]:
        started = time.monotonic()
        entries = [
            entry
            for entry in glossary.entries
            if entry.enabled and entry.source_language == source and entry.target_language == target
        ]
        exact = self._exact(text, entries) if mode in {"exact", "hybrid"} else []
        semantic = (
            self._semantic(text, glossary, entries, source, target)
            if mode in {"semantic", "hybrid"}
            else []
        )
        combined: list[Match] = []
        seen: set[str] = set()
        for match in [*exact, *semantic]:
            if match.entry.entry_id not in seen:
                combined.append(match)
                seen.add(match.entry.entry_id)
        return combined[: self.settings.terminology_candidate_limit], int(
            (time.monotonic() - started) * 1000
        )

    def _exact(self, text: str, entries: list[EntryRecord]) -> list[Match]:
        matches: list[Match] = []
        for entry in entries:
            flags = 0 if entry.case_sensitive else re.IGNORECASE
            pattern = rf"(?<!\w){re.escape(unicodedata.normalize('NFC', entry.source_term))}(?!\w)"
            found = re.search(pattern, unicodedata.normalize("NFC", text), flags)
            if found:
                matches.append(Match(entry, "exact", None, found.span(), "phrase_match"))
        matches.sort(key=lambda item: (-(item.span[1] - item.span[0]), item.span[0]))  # type: ignore[index]
        accepted: list[Match] = []
        for match in matches:
            if not any(self._overlap(match.span, other.span) for other in accepted):
                accepted.append(match)
        return accepted

    def _semantic(
        self,
        text: str,
        glossary: GlossaryDetail,
        entries: list[EntryRecord],
        source: str,
        target: str,
    ) -> list[Match]:
        if not entries:
            return []
        key = (glossary.glossary_id, glossary.revision, source, target)
        with self._lock:
            cached = self._cache.get(key)
        if cached is None:
            documents = [
                ". ".join(
                    filter(
                        None, [entry.source_term, entry.example_context, entry.disambiguation_note]
                    )
                )
                for entry in entries
            ]
            cached = entries, self.embeddings.encode(documents)
            with self._lock:
                self._cache = {key: cached}
        indexed, matrix = cached
        query = self.embeddings.encode([text])[0]
        scores = matrix @ query
        ranked = np.argsort(scores)[::-1]
        return [
            Match(indexed[index], "semantic", float(scores[index]), None, "above_threshold")
            for index in ranked
            if float(scores[index]) >= self.settings.terminology_semantic_threshold
        ]

    @staticmethod
    def _overlap(left: tuple[int, int] | None, right: tuple[int, int] | None) -> bool:
        return bool(left and right and left[0] < right[1] and right[0] < left[1])
