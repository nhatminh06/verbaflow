import re
import unicodedata
from dataclasses import dataclass

TOKEN = re.compile(r"[^\W_]+(?:['’][^\W_]+)*|[^\w\s]", re.UNICODE)


@dataclass(frozen=True, slots=True)
class StabilizedText:
    stable: str
    provisional: str


class TranscriptStabilizer:
    """Word-level local agreement for display only; finalization remains external."""

    def __init__(self, agreements: int = 2) -> None:
        self.agreements = max(2, agreements)
        self._history: list[list[tuple[str, int, int]]] = []

    def update(self, text: str) -> StabilizedText:
        current = self._tokens(text)
        self._history.append(current)
        self._history = self._history[-self.agreements :]
        count = 0
        if len(self._history) == self.agreements:
            for columns in zip(*self._history, strict=False):
                if len({token[0] for token in columns}) != 1:
                    break
                count += 1
        end = current[count - 1][2] if count else 0
        return StabilizedText(text[:end].rstrip(), text[end:].lstrip())

    def reset(self) -> None:
        self._history.clear()

    @staticmethod
    def _tokens(text: str) -> list[tuple[str, int, int]]:
        return [
            (
                unicodedata.normalize("NFC", match.group()).casefold(),
                match.start(),
                match.end(),
            )
            for match in TOKEN.finditer(text)
        ]
