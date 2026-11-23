import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    allowed_origins: frozenset[str] = frozenset({"http://127.0.0.1:5173", "http://localhost:5173"})
    max_sessions: int = 2
    max_session_seconds: float = 120.0
    max_frames_per_session: int = 12_000
    stats_interval_seconds: float = 0.25
    asr_enabled: bool = True
    asr_model: str = "tiny"
    asr_revision: str = "d90ca5fe260221311c53c58e660288d3deb8d356"
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"
    asr_cache_dir: str | None = None
    asr_beam_size: int = 1
    asr_max_concurrent_inference: int = 1
    asr_stop_timeout_seconds: float = 5.0
    speech_threshold: float = 0.0001
    min_speech_ms: int = 300
    end_silence_ms: int = 600
    pre_roll_ms: int = 200
    max_utterance_ms: int = 15_000
    partial_interval_ms: int = 1_500
    translation_enabled: bool = True
    translation_en_es_model: str = "Helsinki-NLP/opus-mt-en-es"
    translation_es_en_model: str = "Helsinki-NLP/opus-mt-es-en"
    translation_en_es_revision: str = "5bc4493d463cf000c1f0b50f8d56886a392ed4ab"
    translation_es_en_revision: str = "c96e2c5399ebfae4fc43d9669556b9afa74bb69d"
    translation_cache_dir: str | None = None
    translation_max_input_chars: int = 2_000
    translation_max_input_tokens: int = 512
    translation_max_output_tokens: int = 512
    translation_concurrency: int = 1
    translation_load_timeout_seconds: float = 60.0
    translation_queue_timeout_seconds: float = 20.0
    translation_timeout_seconds: float = 20.0
    provisional_translation: bool = False
    asr_stabilization_agreements: int = 2
    asr_min_partial_interval_ms: int = 500
    tts_enabled: bool = True
    tts_en_voice: str = "en_US-ljspeech-medium"
    tts_es_voice: str = "es_ES-carlfm-x_low"
    tts_voice_revision: str = "375a0fe641dea077c2a47b4e9a056d6da521eed3"
    tts_cache_dir: str | None = None
    tts_max_text_chars: int = 1_000
    tts_max_audio_seconds: float = 30.0
    tts_timeout_seconds: float = 30.0
    tts_concurrency: int = 1
    tts_chunk_bytes: int = 32_000
    glossary_db_path: str = ".data/glossaries.sqlite3"
    glossary_max_entries: int = 2_000
    glossary_import_max_bytes: int = 1_000_000
    terminology_candidate_limit: int = 5
    terminology_semantic_threshold: float = 0.72
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_revision: str = "bf3bf13ab40c3157080a7ab344c831b9ad18b5eb"
    embedding_cache_dir: str | None = None


def _integer(name: str, default: int) -> int:
    return int(os.getenv(name, default))


DEFAULT_SETTINGS = Settings(
    max_frames_per_session=_integer("VERBAFLOW_MAX_FRAMES_PER_SESSION", 12_000),
    asr_enabled=os.getenv("VERBAFLOW_ASR_ENABLED", "true").lower() == "true",
    asr_model=os.getenv("VERBAFLOW_ASR_MODEL", "tiny"),
    asr_revision=os.getenv("VERBAFLOW_ASR_REVISION", "d90ca5fe260221311c53c58e660288d3deb8d356"),
    asr_device=os.getenv("VERBAFLOW_ASR_DEVICE", "cpu"),
    asr_compute_type=os.getenv("VERBAFLOW_ASR_COMPUTE_TYPE", "int8"),
    asr_cache_dir=os.getenv("VERBAFLOW_ASR_CACHE_DIR"),
    asr_beam_size=_integer("VERBAFLOW_ASR_BEAM_SIZE", 1),
    asr_stop_timeout_seconds=float(os.getenv("VERBAFLOW_ASR_STOP_TIMEOUT_SECONDS", "5")),
    speech_threshold=float(os.getenv("VERBAFLOW_SPEECH_THRESHOLD", "0.0001")),
    min_speech_ms=_integer("VERBAFLOW_MIN_SPEECH_MS", 300),
    end_silence_ms=_integer("VERBAFLOW_END_SILENCE_MS", 600),
    pre_roll_ms=_integer("VERBAFLOW_PRE_ROLL_MS", 200),
    max_utterance_ms=_integer("VERBAFLOW_MAX_UTTERANCE_MS", 15_000),
    partial_interval_ms=_integer("VERBAFLOW_PARTIAL_INTERVAL_MS", 1_500),
    translation_enabled=os.getenv("VERBAFLOW_TRANSLATION_ENABLED", "true").lower() == "true",
    translation_en_es_revision=os.getenv(
        "VERBAFLOW_TRANSLATION_EN_ES_REVISION",
        "5bc4493d463cf000c1f0b50f8d56886a392ed4ab",
    ),
    translation_es_en_revision=os.getenv(
        "VERBAFLOW_TRANSLATION_ES_EN_REVISION",
        "c96e2c5399ebfae4fc43d9669556b9afa74bb69d",
    ),
    translation_cache_dir=os.getenv("VERBAFLOW_TRANSLATION_CACHE_DIR"),
    translation_max_input_chars=_integer("VERBAFLOW_TRANSLATION_MAX_INPUT_CHARS", 2_000),
    translation_max_input_tokens=_integer("VERBAFLOW_TRANSLATION_MAX_INPUT_TOKENS", 512),
    translation_max_output_tokens=_integer("VERBAFLOW_TRANSLATION_MAX_OUTPUT_TOKENS", 512),
    translation_concurrency=_integer("VERBAFLOW_TRANSLATION_CONCURRENCY", 1),
    translation_load_timeout_seconds=float(
        os.getenv("VERBAFLOW_TRANSLATION_LOAD_TIMEOUT_SECONDS", "60")
    ),
    translation_queue_timeout_seconds=float(
        os.getenv("VERBAFLOW_TRANSLATION_QUEUE_TIMEOUT_SECONDS", "20")
    ),
    translation_timeout_seconds=float(os.getenv("VERBAFLOW_TRANSLATION_TIMEOUT_SECONDS", "20")),
    provisional_translation=os.getenv("VERBAFLOW_PROVISIONAL_TRANSLATION", "false").lower()
    == "true",
    asr_stabilization_agreements=_integer("VERBAFLOW_ASR_STABILIZATION_AGREEMENTS", 2),
    asr_min_partial_interval_ms=_integer("VERBAFLOW_ASR_MIN_PARTIAL_INTERVAL_MS", 500),
    tts_enabled=os.getenv("VERBAFLOW_TTS_ENABLED", "true").lower() == "true",
    tts_en_voice=os.getenv("VERBAFLOW_TTS_EN_VOICE", "en_US-ljspeech-medium"),
    tts_es_voice=os.getenv("VERBAFLOW_TTS_ES_VOICE", "es_ES-carlfm-x_low"),
    tts_voice_revision=os.getenv(
        "VERBAFLOW_TTS_VOICE_REVISION", "375a0fe641dea077c2a47b4e9a056d6da521eed3"
    ),
    tts_cache_dir=os.getenv("VERBAFLOW_TTS_CACHE_DIR"),
    tts_max_text_chars=_integer("VERBAFLOW_TTS_MAX_TEXT_CHARS", 1_000),
    tts_max_audio_seconds=float(os.getenv("VERBAFLOW_TTS_MAX_AUDIO_SECONDS", "30")),
    tts_timeout_seconds=float(os.getenv("VERBAFLOW_TTS_TIMEOUT_SECONDS", "30")),
    tts_concurrency=_integer("VERBAFLOW_TTS_CONCURRENCY", 1),
    tts_chunk_bytes=_integer("VERBAFLOW_TTS_CHUNK_BYTES", 32_000),
    glossary_db_path=os.getenv("VERBAFLOW_GLOSSARY_DB", ".data/glossaries.sqlite3"),
    embedding_cache_dir=os.getenv("VERBAFLOW_EMBEDDING_CACHE_DIR"),
)
