from collections import deque
from dataclasses import dataclass

from verbaflow_api.audio.metrics import pcm16_rms
from verbaflow_api.audio.protocol import FRAME_BYTES


@dataclass(frozen=True, slots=True)
class SegmentEvent:
    kind: str
    start_ms: int
    end_ms: int
    audio: bytes = b""
    reason: str = ""


class UtteranceSegmenter:
    """Bounded energy segmentation; not a claim of robust human-speech detection."""

    def __init__(
        self,
        *,
        threshold: float = 0.0001,
        min_speech_ms: int = 300,
        end_silence_ms: int = 600,
        pre_roll_ms: int = 200,
        max_utterance_ms: int = 15_000,
        partial_interval_ms: int = 1_500,
    ) -> None:
        self.threshold = threshold
        self.min_speech_frames = max(1, min_speech_ms // 20)
        self.end_silence_frames = max(1, end_silence_ms // 20)
        self.max_frames = max(1, max_utterance_ms // 20)
        self.partial_frames = max(1, partial_interval_ms // 20)
        self.pre_roll: deque[bytes] = deque(maxlen=max(0, pre_roll_ms // 20))
        self.clock_frames = 0
        self.candidate: list[bytes] = []
        self.audio: list[bytes] = []
        self.silence_frames = 0
        self.active = False
        self.start_ms = 0
        self.next_partial = self.partial_frames

    def push(self, frame: bytes) -> list[SegmentEvent]:
        if len(frame) != FRAME_BYTES:
            raise ValueError("invalid_frame_size")
        events: list[SegmentEvent] = []
        frame_start = self.clock_frames * 20
        self.clock_frames += 1
        loud = pcm16_rms(frame) >= self.threshold
        if not self.active:
            if loud:
                self.candidate.append(frame)
                if len(self.candidate) >= self.min_speech_frames:
                    prefix = list(self.pre_roll)
                    self.audio = prefix + self.candidate
                    self.start_ms = max(0, frame_start - (len(self.audio) - 1) * 20)
                    self.active = True
                    self.silence_frames = 0
                    self.next_partial = max(self.partial_frames, len(self.audio) + 1)
                    events.append(SegmentEvent("started", self.start_ms, self.clock_frames * 20))
                    self.candidate = []
            else:
                for candidate_frame in self.candidate:
                    self.pre_roll.append(candidate_frame)
                self.candidate = []
                self.pre_roll.append(frame)
            return events

        self.audio.append(frame)
        self.silence_frames = 0 if loud else self.silence_frames + 1
        duration_frames = len(self.audio)
        if duration_frames >= self.max_frames:
            events.append(self._finalize("max_duration"))
        elif self.silence_frames >= self.end_silence_frames:
            events.append(self._finalize("silence"))
        elif duration_frames >= self.next_partial:
            events.append(
                SegmentEvent(
                    "partial",
                    self.start_ms,
                    self.clock_frames * 20,
                    b"".join(self.audio),
                )
            )
            self.next_partial += self.partial_frames
        return events

    def flush(self) -> SegmentEvent | None:
        return self._finalize("stop") if self.active else None

    def _finalize(self, reason: str) -> SegmentEvent:
        event = SegmentEvent(
            "final",
            self.start_ms,
            self.clock_frames * 20,
            b"".join(self.audio),
            reason,
        )
        self.pre_roll.clear()
        self.audio = []
        self.candidate = []
        self.active = False
        self.silence_frames = 0
        return event
