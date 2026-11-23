from array import array

import pytest

from verbaflow_api.asr.segmenter import UtteranceSegmenter


def frame(amplitude: int) -> bytes:
    return array("h", [amplitude] * 320).tobytes()


def kinds(segmenter: UtteranceSegmenter, amplitudes: list[int]) -> list[str]:
    return [event.kind for amplitude in amplitudes for event in segmenter.push(frame(amplitude))]


def test_silence_does_not_start_an_utterance() -> None:
    segmenter = UtteranceSegmenter(min_speech_ms=60, end_silence_ms=60)
    assert kinds(segmenter, [0] * 20) == []
    assert segmenter.flush() is None


def test_short_burst_is_rejected() -> None:
    segmenter = UtteranceSegmenter(min_speech_ms=60, end_silence_ms=60)
    assert kinds(segmenter, [12000, 12000, 0, 0, 0]) == []


def test_silence_finalizes_and_preserves_pre_roll() -> None:
    segmenter = UtteranceSegmenter(
        min_speech_ms=60, end_silence_ms=60, pre_roll_ms=40, partial_interval_ms=1000
    )
    events = [
        event
        for amplitude in [0, 0, 12000, 12000, 12000, 12000, 0, 0, 0]
        for event in segmenter.push(frame(amplitude))
    ]
    assert [event.kind for event in events] == ["started", "final"]
    assert events[-1].reason == "silence"
    assert len(events[-1].audio) == 9 * 640


def test_maximum_duration_forces_finalization() -> None:
    segmenter = UtteranceSegmenter(
        min_speech_ms=40,
        end_silence_ms=1000,
        pre_roll_ms=0,
        max_utterance_ms=100,
        partial_interval_ms=1000,
    )
    events = [event for _ in range(5) for event in segmenter.push(frame(12000))]
    assert [event.kind for event in events] == ["started", "final"]
    assert events[-1].reason == "max_duration"
    assert len(events[-1].audio) <= 5 * 640


def test_multiple_sequential_utterances_and_partials() -> None:
    segmenter = UtteranceSegmenter(
        min_speech_ms=40, end_silence_ms=40, pre_roll_ms=0, partial_interval_ms=40
    )
    pattern = [12000] * 4 + [0] * 2 + [12000] * 4 + [0] * 2
    event_kinds = kinds(segmenter, pattern)
    assert event_kinds.count("started") == 2
    assert event_kinds.count("partial") >= 2
    assert event_kinds.count("final") == 2


def test_rejects_invalid_frame() -> None:
    with pytest.raises(ValueError, match="invalid_frame_size"):
        UtteranceSegmenter().push(b"short")
