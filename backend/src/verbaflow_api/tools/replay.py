import argparse
import asyncio
import json
import random
import time
from pathlib import Path

import websockets

from verbaflow_api.audio.protocol import FRAME_BYTES
from verbaflow_api.tools.wav import read_pcm16_mono_16k


async def replay(
    path: Path,
    url: str,
    language: str,
    target_language: str | None,
    paced: bool,
    jitter_ms: int = 0,
    provisional_translation: bool = False,
) -> list[dict[str, object]]:
    pcm = read_pcm16_mono_16k(path)
    events: list[dict[str, object]] = []
    connected_at = time.monotonic()
    async with websockets.connect(url, origin="http://127.0.0.1:5173") as socket:
        await socket.send(
            json.dumps(
                {
                    "type": "start",
                    "version": 1,
                    "encoding": "pcm_s16le",
                    "sample_rate_hz": 16000,
                    "channels": 1,
                    "frame_ms": 20,
                    "asr": True,
                    "language": language,
                    "translate": target_language is not None,
                    "target_language": target_language,
                    "tts": target_language is not None,
                    "provisional_translation": provisional_translation,
                }
            )
        )

        async def receive() -> None:
            async for raw in socket:
                if isinstance(raw, str):
                    event = json.loads(raw)
                    event["client_received_ms"] = int((time.monotonic() - connected_at) * 1000)
                    events.append(event)
                    print(json.dumps(event, ensure_ascii=False))

        receiver = asyncio.create_task(receive())
        while not any(event.get("type") == "asr_ready" for event in events):
            if any(event.get("type") in {"asr_unavailable", "asr_error"} for event in events):
                raise RuntimeError("ASR did not become ready")
            await asyncio.sleep(0.05)
        for offset in range(0, len(pcm), FRAME_BYTES):
            await socket.send(pcm[offset : offset + FRAME_BYTES])
            if paced:
                delay = 0.02 + random.Random(offset).uniform(-jitter_ms, jitter_ms) / 1000
                await asyncio.sleep(max(0, delay))
        for _ in range(30):
            await socket.send(bytes(FRAME_BYTES))
            if paced:
                await asyncio.sleep(0.02)
        await socket.send(json.dumps({"type": "stop"}))
        await receiver
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay licensed 16 kHz PCM WAV into VerbaFlow")
    parser.add_argument("wav", type=Path)
    parser.add_argument("--url", default="ws://127.0.0.1:8000/api/audio/ws")
    parser.add_argument("--language", choices=("auto", "en", "es"), default="auto")
    parser.add_argument("--target-language", choices=("en", "es"))
    parser.add_argument("--mode", choices=("fast", "paced"), default="fast")
    parser.add_argument("--jitter-ms", type=int, default=0)
    parser.add_argument("--provisional-translation", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    events = asyncio.run(
        replay(
            args.wav,
            args.url,
            args.language,
            args.target_language,
            args.mode == "paced",
            args.jitter_ms,
            args.provisional_translation,
        )
    )
    if args.output:
        args.output.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n")
