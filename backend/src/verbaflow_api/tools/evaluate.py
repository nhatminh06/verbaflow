import argparse
import json
import resource
import time
from pathlib import Path

from jiwer import cer, wer

from verbaflow_api.asr.faster_whisper import FasterWhisperEngine
from verbaflow_api.config import Settings
from verbaflow_api.tools.wav import read_pcm16_mono_16k


def normalize(text: str) -> str:
    return " ".join(
        "".join(
            character.lower() for character in text if character.isalnum() or character.isspace()
        ).split()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate local faster-whisper on one speech WAV")
    parser.add_argument("wav", type=Path)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--language", choices=("auto", "en", "es"), default="auto")
    parser.add_argument("--model", default="tiny")
    parser.add_argument("--cache-dir")
    args = parser.parse_args()
    settings = Settings(asr_model=args.model, asr_cache_dir=args.cache_dir)
    engine = FasterWhisperEngine(settings)
    pcm = read_pcm16_mono_16k(args.wav)
    started = time.monotonic()
    result = engine.transcribe(pcm, args.language)
    latency_ms = int((time.monotonic() - started) * 1000)
    reference = normalize(args.reference)
    hypothesis = normalize(result.text)
    print(
        json.dumps(
            {
                "reference": args.reference,
                "hypothesis": result.text,
                "language": result.language,
                "wer": wer(reference, hypothesis),
                "cer": cer(reference, hypothesis),
                "inference_latency_ms_including_lazy_load": latency_ms,
                "audio_duration_ms": len(pcm) // 32,
                "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "normalization": "lowercase, retain alphanumeric/space, collapse whitespace",
            },
            ensure_ascii=False,
            indent=2,
        )
    )
