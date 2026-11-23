import json
from collections.abc import Callable

from verbaflow_api.asr.faster_whisper import FasterWhisperEngine
from verbaflow_api.config import DEFAULT_SETTINGS
from verbaflow_api.glossary.retrieval import SentenceTransformerEmbeddings
from verbaflow_api.translation.marian import MarianTranslationEngine
from verbaflow_api.tts.piper import PiperTtsEngine


def main() -> None:
    settings = DEFAULT_SETTINGS
    asr = FasterWhisperEngine(settings)
    translation = MarianTranslationEngine(settings)
    tts = PiperTtsEngine(settings)
    embeddings = SentenceTransformerEmbeddings(settings)
    results: dict[str, dict[str, str]] = {}

    def prepare(name: str, revision: str, operation: Callable[[], object]) -> None:
        try:
            operation()
            results[name] = {"status": "ready", "revision": revision}
        except Exception as exc:
            results[name] = {
                "status": "unavailable",
                "revision": revision,
                "error_type": type(exc).__name__,
            }

    prepare("asr", settings.asr_revision, asr.load)
    prepare(
        "translation_en_es",
        settings.translation_en_es_revision,
        lambda: translation.load("en", "es"),
    )
    prepare(
        "translation_es_en",
        settings.translation_es_en_revision,
        lambda: translation.load("es", "en"),
    )
    prepare("embeddings", settings.embedding_revision, lambda: embeddings.encode(["readiness"]))
    prepare("tts_en", settings.tts_voice_revision, lambda: tts.load("en"))
    prepare("tts_es", settings.tts_voice_revision, lambda: tts.load("es"))
    print(json.dumps(results, indent=2, sort_keys=True))
    if any(result["status"] != "ready" for result in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
