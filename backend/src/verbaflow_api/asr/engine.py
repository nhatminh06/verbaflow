from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Transcript:
    text: str
    language: str


class SpeechEngine(Protocol):
    @property
    def state(self) -> str: ...

    def transcribe(self, pcm_s16le: bytes, language: str) -> Transcript: ...
