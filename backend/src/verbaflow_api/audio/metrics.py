import math
from array import array

from verbaflow_api.audio.protocol import FRAME_BYTES


def pcm16_rms(frame: bytes) -> float:
    """Return normalized RMS for one little-endian signed PCM16 frame."""
    if len(frame) != FRAME_BYTES:
        raise ValueError(f"expected {FRAME_BYTES} bytes")
    samples = array("h")
    samples.frombytes(frame)
    if samples.itemsize != 2:
        raise RuntimeError("platform signed-short width is not 16 bits")
    if __import__("sys").byteorder != "little":
        samples.byteswap()
    mean_square = sum(float(sample) ** 2 for sample in samples) / len(samples)
    return min(1.0, math.sqrt(mean_square) / 32768.0)
