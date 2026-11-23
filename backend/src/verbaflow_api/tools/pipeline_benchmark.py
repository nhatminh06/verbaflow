import argparse
import hashlib
import json
import math
import platform
import resource
import statistics
import time
from pathlib import Path

from jiwer import cer, wer

from verbaflow_api.asr.faster_whisper import FasterWhisperEngine
from verbaflow_api.config import Settings
from verbaflow_api.tools.evaluate import normalize
from verbaflow_api.tools.wav import read_pcm16_mono_16k
from verbaflow_api.translation.marian import MarianTranslationEngine
from verbaflow_api.tts.piper import PiperTtsEngine


def summarize(values: list[float]) -> dict[str, float | int]:
    if not values:
        raise ValueError("empty_measurements")
    ordered = sorted(values)
    return {
        "n": len(values),
        "min": min(values),
        "p50": statistics.median(values),
        "p95": ordered[math.ceil(len(ordered) * 0.95) - 1],
        "max": max(values),
    }


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def benchmark(manifest_path: Path, limit: int | None = None) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    fixtures = manifest["fixtures"][:limit]
    settings = Settings()
    asr = FasterWhisperEngine(settings)
    translator = MarianTranslationEngine(settings)
    tts = PiperTtsEngine(settings)
    samples = []
    wall_started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    for item in fixtures:
        pcm = read_pcm16_mono_16k(manifest_path.parent / item["file"])
        language = item["language"]
        target = "es" if language == "en" else "en"
        asr_cold = asr.state != "ready"
        started = time.perf_counter_ns()
        transcript = asr.transcribe(pcm, language)
        asr_ms = (time.perf_counter_ns() - started) / 1_000_000
        rss_after_asr = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        translation_cold = translator.state(language, target) != "ready"
        started = time.perf_counter_ns()
        translation = translator.translate(transcript.text, language, target)
        translation_ms = (time.perf_counter_ns() - started) / 1_000_000
        rss_after_translation = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        tts_cold = tts.state(target) != "ready"
        started = time.perf_counter_ns()
        audio = tts.synthesize(translation.text, target)
        tts_ms = (time.perf_counter_ns() - started) / 1_000_000
        rss_after_tts = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        reference = normalize(item["reference"])
        hypothesis = normalize(transcript.text)
        samples.append(
            {
                "file": item["file"],
                "language": language,
                "audio_duration_ms": len(pcm) / 32,
                "wer": wer(reference, hypothesis),
                "cer": cer(reference, hypothesis),
                "asr": {"duration_ms": asr_ms, "cold": asr_cold},
                "translation": {"duration_ms": translation_ms, "cold": translation_cold},
                "tts": {
                    "duration_ms": tts_ms,
                    "cold": tts_cold,
                    "audio_duration_ms": audio.duration_seconds * 1000,
                    "rtf": tts_ms / 1000 / audio.duration_seconds,
                    "output_bytes": len(audio.pcm_s16le),
                },
                "peak_rss": {
                    "after_asr": rss_after_asr,
                    "after_translation": rss_after_translation,
                    "after_tts": rss_after_tts,
                },
            }
        )
    wall_ms = (time.perf_counter_ns() - wall_started) / 1_000_000
    cpu_ms = (time.process_time_ns() - cpu_started) / 1_000_000
    return {
        "schema_version": 1,
        "manifest": manifest,
        "sample_count": len(samples),
        "models": {
            "asr": settings.asr_model,
            "translation_en_es_revision": settings.translation_en_es_revision,
            "translation_es_en_revision": settings.translation_es_en_revision,
            "tts_voice_revision": settings.tts_voice_revision,
        },
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "wall_ms": wall_ms,
            "process_cpu_ms": cpu_ms,
            "process_cpu_percent_of_one_core": cpu_ms / wall_ms * 100,
            "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
        "summary": {
            "wer": summarize([sample["wer"] for sample in samples]),
            "cer": summarize([sample["cer"] for sample in samples]),
            "asr_ms": summarize([sample["asr"]["duration_ms"] for sample in samples]),
            "translation_ms": summarize(
                [sample["translation"]["duration_ms"] for sample in samples]
            ),
            "tts_ms": summarize([sample["tts"]["duration_ms"] for sample in samples]),
            "tts_rtf": summarize([sample["tts"]["rtf"] for sample in samples]),
        },
        "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark pinned local ASR→MT→TTS stages")
    parser.add_argument("--manifest", type=Path, default=Path(".fixtures/m7/manifest.json"))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = benchmark(args.manifest, args.limit)
    report["lockfiles"] = {
        "uv_lock_sha256": digest(Path("uv.lock")),
        "npm_lock_sha256": digest(Path("../frontend/package-lock.json")),
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
