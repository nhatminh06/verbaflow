import wave
from pathlib import Path

from verbaflow_api.audio.protocol import FRAME_BYTES


def read_pcm16_mono_16k(path: Path) -> bytes:
    with wave.open(str(path), "rb") as source:
        properties = (source.getnchannels(), source.getsampwidth(), source.getframerate())
        if properties != (1, 2, 16000):
            raise ValueError(
                "WAV must be 16 kHz, mono, signed 16-bit PCM; "
                f"got channels={properties[0]}, width={properties[1]}, rate={properties[2]}"
            )
        pcm = source.readframes(source.getnframes())
    remainder = len(pcm) % FRAME_BYTES
    return pcm if remainder == 0 else pcm + bytes(FRAME_BYTES - remainder)
