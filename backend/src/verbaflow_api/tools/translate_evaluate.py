import argparse
import json
import platform
import random
import resource
import statistics
import time
from pathlib import Path

import sacrebleu
import torch
import transformers
from sacrebleu.dataset import DATASETS

from verbaflow_api.config import Settings
from verbaflow_api.translation.marian import MarianTranslationEngine


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round((len(ordered) - 1) * fraction))]


def evaluate(direction: str, count: int, seed: int, cache_dir: str | None) -> dict[str, object]:
    source_language, target_language = direction.split("-")
    dataset = DATASETS["wmt13"]
    source_path = Path(dataset.get_source_file(direction))
    reference_path = Path(dataset.get_reference_files(direction)[0])
    sources = source_path.read_text(encoding="utf-8").splitlines()
    references = reference_path.read_text(encoding="utf-8").splitlines()
    indexes = sorted(random.Random(seed).sample(range(len(sources)), min(count, len(sources))))
    settings = Settings(translation_cache_dir=cache_dir)
    engine = MarianTranslationEngine(settings)
    hypotheses: list[str] = []
    selected_references: list[str] = []
    latencies: list[float] = []
    failures: list[dict[str, object]] = []
    started = time.monotonic()
    for index in indexes:
        sample_started = time.monotonic()
        try:
            result = engine.translate(sources[index], source_language, target_language)
            hypotheses.append(result.text)
            selected_references.append(references[index])
            latencies.append((time.monotonic() - sample_started) * 1000)
        except Exception as exc:
            failures.append({"index": index, "error": f"{type(exc).__name__}: {exc}"})
    elapsed = time.monotonic() - started
    bleu = sacrebleu.corpus_bleu(hypotheses, [selected_references])
    chrf = sacrebleu.corpus_chrf(hypotheses, [selected_references])
    return {
        "dataset": "sacreBLEU wmt13",
        "dataset_citation": dataset.citation,
        "direction": direction,
        "sample_selection": {
            "method": "sorted seeded sample without replacement",
            "seed": seed,
            "count": count,
            "indexes": indexes,
        },
        "model_id": engine.model_id(source_language, target_language),
        "model_revision": engine.revision(source_language, target_language),
        "decoding": {
            "num_beams": 1,
            "max_input_tokens": settings.translation_max_input_tokens,
            "max_output_tokens": settings.translation_max_output_tokens,
        },
        "successful_samples": len(hypotheses),
        "failures": failures,
        "bleu": {"score": bleu.score, "signature": str(bleu)},
        "chrf": {"score": chrf.score, "signature": str(chrf)},
        "latency_ms": {
            "median": statistics.median(latencies),
            "p95": percentile(latencies, 0.95),
            "all": latencies,
        },
        "elapsed_seconds": elapsed,
        "throughput_samples_per_second": len(hypotheses) / elapsed,
        "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "sacrebleu": sacrebleu.__version__,
        },
        "examples": [
            {
                "index": index,
                "source": sources[index],
                "reference": references[index],
                "hypothesis": hypothesis,
            }
            for index, hypothesis in zip(indexes, hypotheses, strict=False)
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate local Marian translation on a fixed WMT13 subset"
    )
    parser.add_argument("--direction", choices=("en-es", "es-en"), required=True)
    parser.add_argument("--count", type=int, default=25)
    parser.add_argument("--seed", type=int, default=20261108)
    parser.add_argument("--cache-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args.direction, args.count, args.seed, args.cache_dir)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
