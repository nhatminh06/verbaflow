import wave
from pathlib import Path

import pytest

from verbaflow_api.tools.wav import read_pcm16_mono_16k


def write_wav(path: Path, channels: int, width: int, rate: int, data: bytes) -> None:
    with wave.open(str(path), "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(width)
        target.setframerate(rate)
        target.writeframes(data)


def test_wav_is_validated_and_padded_to_protocol_frame(tmp_path: Path) -> None:
    path = tmp_path / "valid.wav"
    write_wav(path, 1, 2, 16000, bytes(1000))
    assert len(read_pcm16_mono_16k(path)) == 1280


def test_wrong_wav_format_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "stereo.wav"
    write_wav(path, 2, 2, 16000, bytes(1280))
    with pytest.raises(ValueError, match="16 kHz"):
        read_pcm16_mono_16k(path)
