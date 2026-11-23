import argparse
import json
import platform
import resource
import statistics
import tempfile
import time
from pathlib import Path

import sacrebleu

from verbaflow_api.config import Settings
from verbaflow_api.glossary.models import GlossaryCreate
from verbaflow_api.glossary.retrieval import TerminologyRetriever
from verbaflow_api.glossary.service import TerminologyTranslationService
from verbaflow_api.glossary.storage import GlossaryStore
from verbaflow_api.translation.marian import MarianTranslationEngine


def _contains(text: str, term: str) -> bool:
    return term.casefold() in text.casefold()


def evaluate(dataset: Path, glossary_file: Path, cache_dir: str | None) -> dict[str, object]:
    samples = json.loads(dataset.read_text(encoding="utf-8"))
    settings = Settings(translation_cache_dir=cache_dir)
    with tempfile.TemporaryDirectory() as directory:
        store = GlossaryStore(str(Path(directory) / "glossary.sqlite3"))
        glossary = store.create(GlossaryCreate(name="M5 robotics", domain="robotics"))
        store.import_content(
            glossary.glossary_id, glossary_file.read_text(encoding="utf-8"), "json"
        )
        detail = store.detail(glossary.glossary_id)
        retriever = TerminologyRetriever(settings)
        service = TerminologyTranslationService(MarianTranslationEngine(settings), retriever)
        modes = ("baseline", "exact", "semantic", "hybrid")
        reports: dict[str, object] = {}
        for mode in modes:
            hypotheses, references, latencies, retrieved, relevant, applied = [], [], [], 0, 0, 0
            examples = []
            for sample in samples:
                started = time.monotonic()
                if mode == "baseline":
                    result = service.engine.translate(
                        sample["source"], sample["source_language"], sample["target_language"]
                    )
                else:
                    result = service.translate(
                        sample["source"],
                        sample["source_language"],
                        sample["target_language"],
                        detail,
                        mode,
                    )
                latencies.append((time.monotonic() - started) * 1000)
                hypotheses.append(result.text)
                references.append(sample["reference"])
                found = {item["source_term"] for item in result.terminology}
                expected = set(sample["expected"])
                retrieved += len(found)
                relevant += len(found & expected)
                applied += sum(
                    _contains(result.text, item["preferred_translation"])
                    for item in result.terminology
                )
                examples.append(
                    {
                        "source": sample["source"],
                        "hypothesis": result.text,
                        "expected": sorted(expected),
                        "retrieved": sorted(found),
                        "evidence": result.terminology,
                    }
                )
            expected_total = sum(len(item["expected"]) for item in samples)
            reports[mode] = {
                "bleu": sacrebleu.corpus_bleu(hypotheses, [references]).score,
                "chrf": sacrebleu.corpus_chrf(hypotheses, [references]).score,
                "retrieval_precision": relevant / retrieved if retrieved else None,
                "retrieval_recall": relevant / expected_total if expected_total else None,
                "preferred_term_presence": applied / retrieved if retrieved else None,
                "latency_ms_median": statistics.median(latencies),
                "latency_ms_all": latencies,
                "examples": examples,
            }
    return {
        "dataset": str(dataset),
        "glossary": str(glossary_file),
        "samples": len(samples),
        "model_revisions": {
            "embedding": settings.embedding_revision,
            "en_es": settings.translation_en_es_revision,
            "es_en": settings.translation_es_en_revision,
        },
        "modes": reports,
        "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "environment": {"platform": platform.platform(), "python": platform.python_version()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the fixed M5 terminology ablation")
    root = Path(__file__).resolve().parents[3]
    parser.add_argument("--dataset", type=Path, default=root / "evaluation/m5_heldout.json")
    parser.add_argument("--glossary", type=Path, default=root / "evaluation/m5_demo_glossary.json")
    parser.add_argument("--cache-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(
        evaluate(args.dataset, args.glossary, args.cache_dir), ensure_ascii=False, indent=2
    )
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
