import argparse
import json
import statistics
from pathlib import Path

from jiwer import cer, wer


def normalize(text: str) -> str:
    return " ".join(
        "".join(
            character.lower() for character in text if character.isalnum() or character.isspace()
        ).split()
    )


def percentile(values: list[int], fraction: float) -> float:
    ordered = sorted(values)
    return float(ordered[min(len(ordered) - 1, round((len(ordered) - 1) * fraction))])


def evaluate(logs: list[Path], manifest_path: Path) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    references = {item["file"].split(".")[0]: item for item in manifest["fixtures"]}
    samples = []
    for path in logs:
        name = next(key for key in references if key in path.stem)
        events = json.loads(path.read_text(encoding="utf-8"))
        partials = [event for event in events if event["type"] == "transcript_partial"]
        final = next(event for event in events if event["type"] == "transcript_final")
        started = next(event for event in events if event["type"] == "speech_segment_started")
        ended = next(event for event in events if event["type"] == "speech_segment_ended")
        translation = next(event for event in events if event["type"] == "translation_final")
        synthesis = next(event for event in events if event["type"] == "synthesis_completed")
        first_stable = next((event for event in partials if event["stable_text"]), None)
        reference = normalize(references[name]["reference"])
        hypothesis = normalize(final["text"])
        samples.append(
            {
                "fixture": references[name]["file"],
                "audio_duration_ms": round(references[name]["duration_seconds"] * 1000),
                "final_text": final["text"],
                "wer": wer(reference, hypothesis),
                "cer": cer(reference, hypothesis),
                "partial_revisions": len(partials),
                "stable_updates": sum(bool(event["stable_text"]) for event in partials),
                "time_to_first_hypothesis_ms": partials[0]["client_received_ms"]
                - started["client_received_ms"],
                "time_to_first_stable_ms": first_stable["client_received_ms"]
                - started["client_received_ms"]
                if first_stable
                else None,
                "speech_end_to_final_ms": final["client_received_ms"] - ended["client_received_ms"],
                "final_to_translation_ms": translation["client_received_ms"]
                - final["client_received_ms"],
                "final_to_audio_ms": synthesis["client_received_ms"] - final["client_received_ms"],
                "tts_rtf": synthesis["synthesis_latency_ms"] / synthesis["audio_duration_ms"],
                "translation_revisions": len(
                    [
                        event
                        for event in events
                        if event["type"] in {"translation_partial", "translation_final"}
                    ]
                ),
                "tts_revision": synthesis["translation_revision"],
                "final_translation_revision": translation["translation_revision"],
                "asr_coalesced": max(
                    (
                        event["coalesced_partials"]
                        for event in events
                        if event["type"] == "asr_metrics"
                    ),
                    default=0,
                ),
            }
        )
    latency_keys = (
        "time_to_first_hypothesis_ms",
        "time_to_first_stable_ms",
        "speech_end_to_final_ms",
        "final_to_translation_ms",
        "final_to_audio_ms",
    )
    summary = {}
    for key in latency_keys:
        values = [sample[key] for sample in samples if sample[key] is not None]
        summary[key] = {
            "n": len(values),
            "p50": statistics.median(values),
            "p95": percentile(values, 0.95),
        }
    return {
        "method": "paced 20 ms WebSocket replay; client monotonic receive timestamps",
        "samples": samples,
        "latency_ms": summary,
        "comparison": {
            "baseline_a": "raw first hypothesis; final-only translation",
            "experiment_b": "two-hypothesis word-level local agreement",
            "experiment_c": (
                "same stabilization plus bounded coalescing; no coalescing triggered on "
                "these paced samples"
            ),
            "experiment_d": (
                "opt-in provisional translation; full result replaceable and never sent to TTS"
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize M6 paced replay event logs")
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--manifest", type=Path, default=Path(".fixtures/manifest.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(evaluate(args.logs, args.manifest), ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
