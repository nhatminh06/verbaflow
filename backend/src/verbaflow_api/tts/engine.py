from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SynthesizedAudio:
    pcm_s16le: bytes
    sample_rate: int
    channels: int
    sample_width: int
    voice_id: str

    @property
    def duration_seconds(self) -> float:
        return len(self.pcm_s16le) / (self.sample_rate * self.channels * self.sample_width)


class TtsEngine(Protocol):
    def state(self, language: str) -> str: ...

    def voice_id(self, language: str) -> str: ...

    def synthesize(self, text: str, language: str) -> SynthesizedAudio: ...
