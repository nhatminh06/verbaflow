import asyncio

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from verbaflow_api.asr.engine import SpeechEngine
from verbaflow_api.asr.faster_whisper import FasterWhisperEngine
from verbaflow_api.audio.session import SessionRegistry
from verbaflow_api.config import DEFAULT_SETTINGS, Settings
from verbaflow_api.glossary.retrieval import TerminologyRetriever
from verbaflow_api.glossary.service import TerminologyTranslationService
from verbaflow_api.glossary.storage import GlossaryStore
from verbaflow_api.routes.audio_ws import build_router
from verbaflow_api.routes.glossaries import build_glossary_router
from verbaflow_api.routes.health import router as health_router
from verbaflow_api.translation.engine import TranslationEngine
from verbaflow_api.translation.marian import MarianTranslationEngine
from verbaflow_api.tts.engine import TtsEngine
from verbaflow_api.tts.piper import PiperTtsEngine


def create_app(
    settings: Settings = DEFAULT_SETTINGS,
    asr_engine: SpeechEngine | None = None,
    translation_engine: TranslationEngine | None = None,
    tts_engine: TtsEngine | None = None,
    glossary_store: GlossaryStore | None = None,
) -> FastAPI:
    app = FastAPI(title="VerbaFlow Streaming Speech Translation", version="0.8.0")
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver"],
    )

    @app.middleware("http")
    async def reject_cross_site_browser_requests(request, call_next):  # type: ignore[no-untyped-def]
        origin = request.headers.get("origin")
        if origin is not None and origin not in settings.allowed_origins:
            return JSONResponse({"detail": "origin_not_allowed"}, status_code=403)
        return await call_next(request)

    registry = SessionRegistry(settings.max_sessions)
    engine = asr_engine or FasterWhisperEngine(settings)
    inference_semaphore = asyncio.Semaphore(settings.asr_max_concurrent_inference)
    translator = translation_engine or MarianTranslationEngine(settings)
    translation_semaphore = asyncio.Semaphore(settings.translation_concurrency)
    synthesizer = tts_engine or PiperTtsEngine(settings)
    store = glossary_store or GlossaryStore(
        settings.glossary_db_path, settings.glossary_max_entries
    )
    terminology = TerminologyTranslationService(translator, TerminologyRetriever(settings))
    tts_semaphore = asyncio.Semaphore(settings.tts_concurrency)
    app.state.session_registry = registry
    app.state.asr_engine = engine
    app.state.translation_engine = translator
    app.state.tts_engine = synthesizer
    app.state.glossary_store = store
    app.include_router(health_router)
    app.include_router(build_glossary_router(store, settings))
    app.include_router(
        build_router(
            settings,
            registry,
            engine,
            inference_semaphore,
            translator,
            translation_semaphore,
            synthesizer,
            tts_semaphore,
            store,
            terminology,
        )
    )
    return app


app = create_app()
